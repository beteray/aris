from __future__ import annotations

from datetime import datetime, timezone

from jarvis.internet.web_search import SearchResult


def rank_results(query: str, results: list[SearchResult]) -> list[SearchResult]:
    terms = {term.casefold() for term in query.split() if len(term) > 2}
    now_year = str(datetime.now(timezone.utc).year)

    def score(result: SearchResult) -> float:
        haystack = f"{result.title} {result.snippet}".casefold()
        relevance = sum(1.0 for term in terms if term in haystack)
        freshness = 1.0 if now_year in haystack or now_year in result.published_at else 0.0
        source_score = 0.5 if result.source else 0.0
        return result.score + relevance + freshness + source_score

    return sorted(results, key=score, reverse=True)

