from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any

from jarvis.backend.config import JarvisConfig
from jarvis.backend.status import FeatureStatus, HealthCheck


@dataclass(frozen=True)
class SearchResult:
    title: str
    url: str
    snippet: str

    def to_dict(self) -> dict[str, str]:
        return {"title": self.title, "url": self.url, "snippet": self.snippet}


class WebSearchProvider:
    def __init__(self, config: JarvisConfig) -> None:
        self.config = config

    def health_check(self) -> HealthCheck:
        if not self.config.searxng_url:
            return HealthCheck(
                name="web_search",
                status=FeatureStatus.NOT_CONFIGURED,
                message="SearXNG URL is not configured.",
            )
        return HealthCheck(
            name="web_search",
            status=FeatureStatus.PARTIAL,
            message="SearXNG URL is configured; search can be tested on demand.",
            details={"searxng_url": self.config.searxng_url},
        )

    def search(self, query: str, limit: int = 5) -> list[SearchResult]:
        if not self.config.searxng_url:
            raise RuntimeError("SearXNG URL is not configured.")
        encoded = urllib.parse.urlencode({"q": query, "format": "json"})
        url = f"{self.config.searxng_url}/search?{encoded}"
        with urllib.request.urlopen(url, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
        raw_results = payload.get("results", [])
        if not isinstance(raw_results, list):
            return []
        results: list[SearchResult] = []
        for item in raw_results[: max(1, min(limit, 10))]:
            if not isinstance(item, dict):
                continue
            results.append(
                SearchResult(
                    title=str(item.get("title", "")),
                    url=str(item.get("url", "")),
                    snippet=str(item.get("content", "")),
                )
            )
        return results
