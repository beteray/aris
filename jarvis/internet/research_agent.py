from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable
from urllib.parse import urlparse

from jarvis.internet.page_reader import PageReadResult, read_public_page, validate_public_url
from jarvis.internet.source_ranker import classify_source_quality, freshness_score, rank_results
from jarvis.internet.web_search import SearchResult, WebSearchError, WebSearchNotConfigured, WebSearchProvider


FRESHNESS_MARKERS = {
    "dzisiaj",
    "teraz",
    "najnowsze",
    "najnowszy",
    "aktualne",
    "aktualny",
    "swieze",
    "swiezy",
    "latest",
    "current",
    str(datetime.now(timezone.utc).year),
}


@dataclass(frozen=True)
class ResearchRequest:
    raw_query: str
    normalized_query: str
    language: str
    intent: str
    freshness_required: bool
    max_sources: int = 5
    require_citations: bool = True
    user_context: dict[str, Any] = field(default_factory=dict)
    source_types: list[str] = field(default_factory=list)
    safe_mode: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "raw_query": self.raw_query,
            "normalized_query": self.normalized_query,
            "language": self.language,
            "intent": self.intent,
            "freshness_required": self.freshness_required,
            "max_sources": self.max_sources,
            "require_citations": self.require_citations,
            "user_context": self.user_context,
            "source_types": self.source_types,
            "safe_mode": self.safe_mode,
        }


@dataclass(frozen=True)
class SourceResult:
    title: str
    url: str
    snippet: str
    domain: str
    published_date: str | None
    fetched_at: str | None
    source_quality: str
    freshness_score: float
    used_in_answer: bool
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "url": self.url,
            "snippet": self.snippet,
            "domain": self.domain,
            "published_date": self.published_date,
            "fetched_at": self.fetched_at,
            "source_quality": self.source_quality,
            "freshness_score": self.freshness_score,
            "used_in_answer": self.used_in_answer,
            "error": self.error,
        }


@dataclass(frozen=True)
class ResearchResult:
    status: str
    query: str
    summary: str
    key_points: list[str]
    sources: list[SourceResult]
    citations: list[dict[str, Any]]
    freshness_notes: list[str]
    confidence: str
    missing_configuration: list[str]
    errors: list[str]
    suggested_next_step: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "query": self.query,
            "summary": self.summary,
            "key_points": self.key_points,
            "sources": [source.to_dict() for source in self.sources],
            "citations": self.citations,
            "freshness_notes": self.freshness_notes,
            "confidence": self.confidence,
            "missing_configuration": self.missing_configuration,
            "errors": self.errors,
            "suggested_next_step": self.suggested_next_step,
        }


class WebResearchAgent:
    def __init__(
        self,
        provider: WebSearchProvider,
        page_reader: Callable[..., PageReadResult] = read_public_page,
        url_validator: Callable[[str], str] = validate_public_url,
    ) -> None:
        self.provider = provider
        self.page_reader = page_reader
        self.url_validator = url_validator

    def create_request(
        self,
        query: str,
        *,
        max_sources: int = 5,
        require_citations: bool = True,
        user_context: dict[str, Any] | None = None,
        source_types: list[str] | None = None,
    ) -> ResearchRequest:
        clean = " ".join(query.strip().split())
        normalized = _normalize(clean)
        return ResearchRequest(
            raw_query=clean,
            normalized_query=normalized,
            language="pl" if re.search(r"[ąćęłńóśźż]", clean, flags=re.IGNORECASE) else "unknown",
            intent=_detect_intent(normalized),
            freshness_required=detect_freshness_required(normalized),
            max_sources=max(1, min(int(max_sources), 10)),
            require_citations=require_citations,
            user_context=dict(user_context or {}),
            source_types=list(source_types or []),
            safe_mode=True,
        )

    def research(self, request: ResearchRequest) -> ResearchResult:
        if not request.normalized_query:
            return ResearchResult(
                status="UNSUPPORTED",
                query=request.raw_query,
                summary="Brakuje tematu researchu.",
                key_points=[],
                sources=[],
                citations=[],
                freshness_notes=[],
                confidence="none",
                missing_configuration=[],
                errors=["Missing research query."],
                suggested_next_step="Podaj temat lub pytanie do sprawdzenia.",
            )
        try:
            results = self.provider.search(request.raw_query, limit=request.max_sources)
        except WebSearchNotConfigured as exc:
            return ResearchResult(
                status="NOT_CONFIGURED",
                query=request.raw_query,
                summary="Research nie został wykonany, ponieważ brakuje skonfigurowanego dostawcy wyszukiwania.",
                key_points=[],
                sources=[],
                citations=[],
                freshness_notes=_freshness_notes(request, []),
                confidence="none",
                missing_configuration=["SearXNG"],
                errors=[str(exc)],
                suggested_next_step="Skonfiguruj SearXNG albo jawnie użyj web.open_search_fallback.",
            )
        except WebSearchError as exc:
            return _failed_result(request, str(exc))
        except Exception as exc:
            return _failed_result(request, f"Unexpected search provider error: {exc}")

        ranked = rank_results(request.raw_query, results, freshness_required=request.freshness_required)
        sources: list[SourceResult] = []
        errors: list[str] = []
        key_points: list[str] = []
        fetched_count = 0
        for result in ranked[: request.max_sources]:
            source, point = self._collect_source(result, request)
            sources.append(source)
            if source.error:
                errors.append(f"{source.url}: {source.error}")
            if source.fetched_at:
                fetched_count += 1
            if point:
                key_points.append(point)

        if not sources:
            status = "PARTIAL"
            summary = "Wyszukiwanie zakończyło się bez zwróconych źródeł. Niczego nie podsumowano."
            confidence = "none"
        elif fetched_count == len(sources):
            status = "OK"
            summary = _summary(request.raw_query, sources)
            confidence = "medium" if len(sources) < 3 else "high"
        else:
            status = "PARTIAL"
            summary = _summary(request.raw_query, sources)
            confidence = "low" if fetched_count == 0 else "medium"

        citations = [
            {
                "title": source.title,
                "url": source.url,
                "domain": source.domain,
                "used_in_answer": source.used_in_answer,
            }
            for source in sources
            if source.used_in_answer
        ] if request.require_citations else []
        return ResearchResult(
            status=status,
            query=request.raw_query,
            summary=summary,
            key_points=key_points[:5],
            sources=sources,
            citations=citations,
            freshness_notes=_freshness_notes(request, sources),
            confidence=confidence,
            missing_configuration=[],
            errors=errors,
            suggested_next_step=(
                "Sprawdź błędy źródeł i ponów research."
                if errors
                else "Zweryfikuj najważniejsze wnioski w podanych źródłach."
            ),
        )

    def _collect_source(self, result: SearchResult, request: ResearchRequest) -> tuple[SourceResult, str]:
        domain = (urlparse(result.url).hostname or "").casefold()
        quality = classify_source_quality(result.url, result.source)
        published = result.published_at or None
        fetched_at: str | None = None
        error: str | None = None
        point = result.snippet.strip()
        safe_url = False
        try:
            self.url_validator(result.url)
            safe_url = True
            page = self.page_reader(result.url, max_chars=2400)
            fetched_at = datetime.now(timezone.utc).isoformat()
            if page.text.strip():
                point = _compact_point(page.text)
        except ValueError as exc:
            point = ""
            error = str(exc)
        except Exception as exc:
            error = str(exc)
        used = bool(point) and safe_url
        return (
            SourceResult(
                title=result.title or domain or result.url,
                url=result.url,
                snippet=point,
                domain=domain,
                published_date=published,
                fetched_at=fetched_at,
                source_quality=quality,
                freshness_score=freshness_score(result),
                used_in_answer=used,
                error=error,
            ),
            point,
        )


def detect_freshness_required(query: str) -> bool:
    normalized = _normalize(query)
    return any(marker in normalized.split() for marker in FRESHNESS_MARKERS)


def _normalize(value: str) -> str:
    text = unicodedata.normalize("NFKD", value.casefold())
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(re.sub(r"[^\w]+", " ", text).split())


def _detect_intent(normalized: str) -> str:
    if any(marker in normalized for marker in ["porownaj zrodla", "compare sources", "najlepsza opcja"]):
        return "compare_sources"
    if any(marker in normalized for marker in ["blad", "error", "rozwiazanie"]):
        return "troubleshooting_research"
    if detect_freshness_required(normalized):
        return "fresh_research"
    return "general_research"


def _compact_point(text: str) -> str:
    clean = " ".join(text.split())
    return clean[:500]


def _summary(query: str, sources: list[SourceResult]) -> str:
    used = [source for source in sources if source.used_in_answer]
    if not used:
        return f"Nie udało się odczytać treści źródeł dla: {query}."
    points = " ".join(f"{index}) {source.snippet[:180]}" for index, source in enumerate(used[:3], start=1))
    source_lines = " ".join(f"{source.title}: {source.url}" for source in used[:5])
    return f"Research dla „{query}”: {points}\nŹródła: {source_lines}"


def _freshness_notes(request: ResearchRequest, sources: list[SourceResult]) -> list[str]:
    if not request.freshness_required:
        return ["Zapytanie nie wymagało informacji bieżących."]
    if not sources:
        return ["Wymagana była świeżość, ale nie pozyskano źródeł."]
    notes: list[str] = []
    for source in sources:
        notes.append(
            f"{source.domain or source.url}: {source.published_date}"
            if source.published_date
            else f"{source.domain or source.url}: data publikacji nieznana"
        )
    return notes


def _failed_result(request: ResearchRequest, error: str) -> ResearchResult:
    return ResearchResult(
        status="FAILED",
        query=request.raw_query,
        summary="Research nie został wykonany z powodu błędu dostawcy wyszukiwania.",
        key_points=[],
        sources=[],
        citations=[],
        freshness_notes=_freshness_notes(request, []),
        confidence="none",
        missing_configuration=[],
        errors=[error],
        suggested_next_step="Sprawdź konfigurację i dostępność SearXNG, potem ponów research.",
    )
