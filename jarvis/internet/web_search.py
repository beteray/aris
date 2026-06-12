from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from jarvis.backend.config import JarvisConfig
from jarvis.backend.status import FeatureStatus, HealthCheck


class WebSearchError(RuntimeError):
    pass


class WebSearchNotConfigured(WebSearchError):
    pass


@dataclass(frozen=True)
class SearchResult:
    title: str
    url: str
    snippet: str
    source: str = ""
    published_at: str = ""
    score: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "url": self.url,
            "snippet": self.snippet,
            "source": self.source,
            "published_at": self.published_at,
            "score": self.score,
        }


class WebSearchProvider:
    def __init__(self, config: JarvisConfig) -> None:
        self.config = config
        self.last_test_status = "NOT_TESTED"
        self.last_error = ""
        self.last_test_at = ""
        self.last_response_time_ms: float | None = None
        self.last_engines: list[str] = []
        self.last_result_count: int | None = None

    @property
    def provider_name(self) -> str:
        return "searxng" if self.config.search_provider == "searxng" and self.config.searxng_url else "browser_fallback"

    def health_check(self) -> HealthCheck:
        provider = self.provider_status(probe=False)
        details = {
            **provider,
            "searxng_url": self.config.searxng_url,
            "last_test_status": self.last_test_status,
            "last_error": self.last_error,
            "browser_fallback_available": True,
        }
        if self.provider_name != "searxng":
            return HealthCheck(
                name="web_search",
                status=FeatureStatus.NOT_CONFIGURED,
                message="Web/Search nie ma skonfigurowanego SearXNG; dostępny jest tylko fallback przeglądarkowy.",
                details=details,
            )
        status = FeatureStatus.ERROR if provider["status"] == "FAILED" else FeatureStatus.PARTIAL
        message = (
            "SearXNG zwrócił błąd podczas ostatniego testu."
            if status == FeatureStatus.ERROR
            else "SearXNG jest skonfigurowany; status WORKING wymaga udanego wyszukiwania."
        )
        if provider["status"] == "OK":
            status = FeatureStatus.WORKING
            message = "SearXNG został zweryfikowany przez udane wyszukiwanie."
        return HealthCheck(name="web_search", status=status, message=message, details=details)

    def provider_status(self, probe: bool = False, query: str = "Python official documentation") -> dict[str, Any]:
        if self.provider_name != "searxng":
            return {
                "status": "NOT_CONFIGURED",
                "configured": False,
                "provider": "browser_fallback",
                "url": "",
                "config_source": self.config.searxng_config_source,
                "reachable": False,
                "response_time_ms": None,
                "engines": [],
                "result_count": None,
                "last_test_at": self.last_test_at,
                "error": "",
                "suggested_next_step": (
                    "Set ARIS_SEARXNG_URL to a trusted SearXNG endpoint, then run "
                    "tools/check_live_web_research.py."
                ),
            }
        if probe:
            started = time.perf_counter()
            try:
                results = self.search(query, limit=3)
                self.last_response_time_ms = round((time.perf_counter() - started) * 1000, 2)
                self.last_engines = sorted({item.source for item in results if item.source})
                self.last_result_count = len(results)
            except WebSearchError:
                self.last_response_time_ms = round((time.perf_counter() - started) * 1000, 2)
                self.last_result_count = None
        status = {"WORKING": "OK", "ERROR": "FAILED", "NOT_TESTED": "PARTIAL"}.get(
            self.last_test_status, "PARTIAL"
        )
        return {
            "status": status,
            "configured": True,
            "provider": "searxng",
            "url": self.config.searxng_url,
            "config_source": self.config.searxng_config_source,
            "reachable": True if status == "OK" else False if status == "FAILED" else None,
            "response_time_ms": self.last_response_time_ms,
            "engines": list(self.last_engines),
            "result_count": self.last_result_count,
            "last_test_at": self.last_test_at,
            "error": self.last_error,
            "suggested_next_step": (
                "Run tools/check_live_web_research.py."
                if status != "FAILED"
                else "Check the configured SearXNG URL and ensure JSON search is enabled."
            ),
        }

    def search(self, query: str, limit: int | None = None) -> list[SearchResult]:
        clean = query.strip()
        if not clean:
            raise ValueError("Search query cannot be empty.")
        if self.provider_name != "searxng":
            raise WebSearchNotConfigured("Web/Search nie jest skonfigurowany: brakuje adresu SearXNG.")
        params = {
            "q": clean,
            "format": "json",
            "language": self.config.search_language,
        }
        encoded = urllib.parse.urlencode({key: value for key, value in params.items() if value})
        url = f"{self._validated_provider_base_url()}/search?{encoded}"
        request = urllib.request.Request(url, headers={"User-Agent": "JarvisWebSearch/0.1"})
        try:
            with urllib.request.urlopen(request, timeout=self.config.search_timeout_seconds) as response:
                raw = response.read(2_000_000)
            payload = json.loads(raw.decode("utf-8", errors="replace"))
        except Exception as exc:
            self._record_test("ERROR", str(exc))
            raise WebSearchError(f"SearXNG search failed: {exc}") from exc
        raw_results = payload.get("results", [])
        if not isinstance(raw_results, list):
            self._record_test("ERROR", "SearXNG JSON does not contain a results list.")
            raise WebSearchError("SearXNG returned invalid JSON results.")
        result_limit = max(1, min(limit or self.config.search_max_results, 20))
        results: list[SearchResult] = []
        for item in raw_results[:result_limit]:
            if not isinstance(item, dict):
                continue
            result_url = str(item.get("url", "")).strip()
            if not result_url.startswith(("http://", "https://")):
                continue
            results.append(
                SearchResult(
                    title=str(item.get("title", "")).strip(),
                    url=result_url,
                    snippet=str(item.get("content", item.get("snippet", ""))).strip(),
                    source=str(item.get("engine", item.get("source", ""))).strip(),
                    published_at=str(item.get("publishedDate", item.get("published_at", ""))).strip(),
                    score=float(item.get("score", 0.0) or 0.0),
                )
            )
        self._record_test("WORKING", "")
        return results

    def browser_fallback_url(self, query: str) -> str:
        template = self.config.search_browser_fallback_url
        encoded = urllib.parse.quote_plus(query.strip())
        return template.format(query=encoded)

    def _record_test(self, status: str, error: str) -> None:
        self.last_test_status = status
        self.last_error = error
        self.last_test_at = datetime.now(timezone.utc).isoformat()

    def _validated_provider_base_url(self) -> str:
        base_url = self.config.searxng_url
        parsed = urllib.parse.urlparse(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            message = "SearXNG endpoint must be an http/https URL without embedded credentials."
            self._record_test("ERROR", message)
            raise WebSearchError(message)
        return base_url
