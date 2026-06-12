from __future__ import annotations

import webbrowser
from typing import Any

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.tool_registry import ToolContext
from jarvis.internet.news_engine import NewsEngine
from jarvis.internet.web_search import WebSearchError, WebSearchNotConfigured, WebSearchProvider


def web_search_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    query = str(args.get("query", "")).strip()
    if not query:
        return ToolExecution.error("Missing required argument: query")
    provider = context.web_search if context.web_search is not None else WebSearchProvider(context.config)
    try:
        results = provider.search(query, limit=int(args.get("limit", context.config.search_max_results)))
    except WebSearchNotConfigured:
        return _browser_fallback(query, provider)
    except WebSearchError as exc:
        return ToolExecution.error(str(exc), data={"provider": "searxng", "query": query, "results": []})
    if not results:
        return ToolExecution.success(
            "Nie znalazłem wyników dla tego zapytania.",
            data={"provider": "searxng", "query": query, "results": [], "summary": ""},
            verification={"verified": True, "provider": "searxng", "count": 0},
        )
    return ToolExecution.success(
        _short_results_message(results),
        data={"provider": "searxng", "query": query, "results": [result.to_dict() for result in results]},
        verification={"verified": True, "provider": "searxng", "count": len(results)},
    )


def news_summary_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    query = str(args.get("query", "")).strip() or "najnowsze wiadomości dzisiaj"
    provider = context.web_search if context.web_search is not None else WebSearchProvider(context.config)
    try:
        data = NewsEngine(provider).search(query, limit=int(args.get("limit", context.config.search_max_results)))
    except WebSearchNotConfigured:
        return _browser_fallback(query, provider)
    except WebSearchError as exc:
        return ToolExecution.error(str(exc), data={"provider": "searxng", "query": query, "results": []})
    return ToolExecution.success(
        str(data["summary"]),
        data=data,
        verification={"verified": True, "provider": "searxng", "count": len(data["results"])},
    )


def fact_check_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    query = str(args.get("query", "")).strip()
    if not query:
        return ToolExecution.error("Podaj twierdzenie lub temat do sprawdzenia.")
    result = web_search_tool({**args, "query": query}, context)
    if result.status.value != "SUCCESS":
        return result
    data = dict(result.data)
    data["fact_check"] = True
    data["conclusion"] = "UNVERIFIED"
    return ToolExecution.success(
        "Znalazłem źródła do weryfikacji. Nie oznaczam twierdzenia jako potwierdzone bez jednoznacznych dowodów.",
        data=data,
        verification=result.verification,
    )


def research_summary_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return web_search_tool(args, context)


def browser_open_search_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    query = str(args.get("query", "")).strip()
    if not query:
        return ToolExecution.error("Missing required argument: query")
    provider = context.web_search if context.web_search is not None else WebSearchProvider(context.config)
    url = provider.browser_fallback_url(query)
    try:
        opened = bool(webbrowser.open(url, new=2))
    except Exception as exc:
        return ToolExecution.error(f"Could not open browser search: {exc}", data={"query": query, "browser_url": url})
    if not opened:
        return ToolExecution.error("Browser did not confirm opening the search URL.", data={"query": query, "browser_url": url})
    return ToolExecution.success(
        "Browser search opened.",
        data={"query": query, "browser_url": url, "browser_opened": True},
        verification={"verified": True, "external_ui_opened": True},
    )


def _browser_fallback(query: str, provider: WebSearchProvider) -> ToolExecution:
    return ToolExecution.not_configured(
        "Web/Search is not configured. Use browser.open_search explicitly or configure SearXNG.",
        data={
            "provider": "browser_fallback",
            "query": query,
            "browser_url": provider.browser_fallback_url(query),
            "browser_opened": False,
            "suggested_tool": "browser.open_search",
            "results": [],
            "summary_generated": False,
        },
    )


def _short_results_message(results: list[Any]) -> str:
    titles = [str(result.title or result.snippet[:100]).strip() for result in results[:3]]
    return "Znalazłem aktualne wyniki: " + " ".join(f"{index}) {title}" for index, title in enumerate(titles, start=1))
