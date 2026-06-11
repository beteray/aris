from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import urlparse

from jarvis.internet.web_search import SearchResult


QUALITY_LABELS = {"official", "reputable", "community", "unknown", "low_quality"}


def classify_source_quality(url: str, source: str = "") -> str:
    domain = (urlparse(url).hostname or "").casefold()
    text = f"{domain} {source}".casefold()
    if domain.endswith((".gov", ".edu")) or _matches_domain(
        domain, {"docs.python.org", "learn.microsoft.com", "developer.mozilla.org"}
    ):
        return "official"
    if _matches_domain(domain, {"reuters.com", "apnews.com", "bbc.com", "bbc.co.uk", "nasa.gov", "who.int"}):
        return "reputable"
    if _matches_domain(domain, {"stackoverflow.com", "reddit.com", "github.com", "wikipedia.org"}):
        return "community"
    if any(marker in text for marker in ["spam", "clickbait", "free-download", "warez"]):
        return "low_quality"
    return "unknown"


def _matches_domain(domain: str, candidates: set[str]) -> bool:
    return any(domain == candidate or domain.endswith(f".{candidate}") for candidate in candidates)


def freshness_score(result: SearchResult) -> float:
    haystack = f"{result.title} {result.snippet} {result.published_at}".casefold()
    current_year = datetime.now(timezone.utc).year
    for offset, score in [(0, 1.0), (1, 0.7), (2, 0.4)]:
        if str(current_year - offset) in haystack:
            return score
    return 0.0


def rank_results(query: str, results: list[SearchResult], freshness_required: bool = False) -> list[SearchResult]:
    terms = {term.casefold() for term in query.split() if len(term) > 2}

    def score(result: SearchResult) -> float:
        haystack = f"{result.title} {result.snippet}".casefold()
        relevance = sum(1.0 for term in terms if term in haystack)
        freshness = freshness_score(result) * (2.0 if freshness_required else 1.0)
        source_score = 0.5 if result.source else 0.0
        quality_score = {
            "official": 2.0,
            "reputable": 1.5,
            "community": 0.5,
            "unknown": 0.0,
            "low_quality": -2.0,
        }[classify_source_quality(result.url, result.source)]
        return result.score + relevance + freshness + source_score + quality_score

    return sorted(results, key=score, reverse=True)
