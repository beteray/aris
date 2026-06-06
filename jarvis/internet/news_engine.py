from __future__ import annotations

from typing import Any

from jarvis.internet.source_ranker import rank_results
from jarvis.internet.web_search import SearchResult, WebSearchProvider


class NewsEngine:
    def __init__(self, provider: WebSearchProvider) -> None:
        self.provider = provider

    def search(self, query: str, limit: int = 5) -> dict[str, Any]:
        results = rank_results(query, self.provider.search(query, limit=limit))
        return {
            "query": query,
            "provider": self.provider.provider_name,
            "results": [self._with_confidence(result) for result in results],
            "summary": self._summary(results),
            "source_urls": [result.url for result in results],
        }

    def _summary(self, results: list[SearchResult]) -> str:
        if not results:
            return "Nie znalazłem aktualnych wyników dla tego zapytania."
        items = [f"{index}) {result.title or result.snippet[:100]}" for index, result in enumerate(results[:3], start=1)]
        return "Sprawdziłem aktualne źródła. Najważniejsze: " + " ".join(items)

    def _with_confidence(self, result: SearchResult) -> dict[str, Any]:
        data = result.to_dict()
        text = f"{result.title} {result.snippet}".casefold()
        if any(marker in text for marker in {"rumor", "plotka", "leak", "wyciek", "rzekomo"}):
            confidence = "RUMOR"
        elif result.source:
            confidence = "LIKELY"
        else:
            confidence = "UNVERIFIED"
        data["confidence"] = confidence
        return data
