from __future__ import annotations

from typing import Any

from jarvis.backend.action_types import ActionStatus, ToolExecution
from jarvis.backend.tool_registry import ToolContext
from jarvis.internet.page_reader import is_obviously_unsafe_url, read_public_page
from jarvis.internet.research_agent import WebResearchAgent, detect_freshness_required
from jarvis.internet.source_ranker import classify_source_quality, freshness_score, rank_results
from jarvis.internet.web_search import SearchResult, WebSearchProvider
from jarvis.tools.web_tools import browser_open_search_tool


def web_research_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    query = str(args.get("query", "")).strip()
    agent = _agent(context)
    request = agent.create_request(
        query,
        max_sources=int(args.get("max_sources", args.get("limit", 5))),
        require_citations=bool(args.get("require_citations", True)),
        user_context=args.get("user_context") if isinstance(args.get("user_context"), dict) else None,
        source_types=args.get("source_types") if isinstance(args.get("source_types"), list) else None,
    )
    result = agent.research(request)
    payload = result.to_dict()
    status = {
        "OK": ActionStatus.SUCCESS,
        "PARTIAL": ActionStatus.PARTIAL,
        "NOT_CONFIGURED": ActionStatus.NOT_CONFIGURED,
    }.get(result.status, ActionStatus.ERROR)
    return ToolExecution(
        status=status,
        message=result.summary,
        data=payload,
        verification={
            "verified": result.status == "OK",
            "provider": agent.provider.provider_name,
            "source_count": len(result.sources),
            "citation_count": len(result.citations),
            "sources_fetched": sum(1 for source in result.sources if source.fetched_at),
        },
    )


def web_read_page_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    url = str(args.get("url", "")).strip()
    if not url:
        return ToolExecution.error("Podaj publiczny adres http/https do odczytu.")
    try:
        page = read_public_page(url, max_chars=int(args.get("max_chars", 5000)))
    except ValueError as exc:
        return ToolExecution.error(f"Unsafe or unsupported page URL: {exc}", data={"url": url, "page_read": False})
    except Exception as exc:
        return ToolExecution.error(f"Could not read public page: {exc}", data={"url": url, "page_read": False})
    summary = " ".join(page.text.split())[:800]
    return ToolExecution.success(
        f"Public page read completed. Deterministic excerpt summary: {summary}",
        data={**page.to_dict(), "page_read": True, "summary": summary, "summary_method": "deterministic_excerpt"},
        verification={"verified": True, "url": page.url, "text_chars": len(page.text)},
    )


def web_rank_sources_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    del context
    query = str(args.get("query", "")).strip()
    raw_sources = args.get("sources")
    if not isinstance(raw_sources, list):
        return ToolExecution.error("Podaj listę źródeł do oceny.")
    results = [
        SearchResult(
            title=str(item.get("title", "")),
            url=str(item.get("url", "")),
            snippet=str(item.get("snippet", "")),
            source=str(item.get("source", "")),
            published_at=str(item.get("published_date", item.get("published_at", ""))),
            score=float(item.get("score", 0.0) or 0.0),
        )
        for item in raw_sources
        if isinstance(item, dict) and not is_obviously_unsafe_url(str(item.get("url", "")))
    ]
    ranked = rank_results(query, results, freshness_required=detect_freshness_required(query))
    payload = [
        {
            **result.to_dict(),
            "source_quality": classify_source_quality(result.url, result.source),
            "freshness_score": freshness_score(result),
        }
        for result in ranked
    ]
    return ToolExecution.success(
        f"Ranked {len(payload)} supplied sources without fetching them.",
        data={"query": query, "sources": payload},
        verification={"verified": True, "network_used": False, "count": len(payload)},
    )


def web_freshness_check_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    del context
    query = str(args.get("query", "")).strip()
    required = detect_freshness_required(query)
    raw_sources = args.get("sources")
    notes = []
    if isinstance(raw_sources, list):
        for item in raw_sources:
            if isinstance(item, dict):
                notes.append(
                    str(item.get("published_date") or item.get("published_at") or "data publikacji nieznana")
                )
    return ToolExecution.success(
        "Freshness requirement detected." if required else "No explicit freshness requirement detected.",
        data={"query": query, "freshness_required": required, "freshness_notes": notes},
        verification={"verified": True, "network_used": False},
    )


def web_open_search_fallback_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return browser_open_search_tool(args, context)


def _agent(context: ToolContext) -> WebResearchAgent:
    if context.web_research is not None:
        return context.web_research
    provider = context.web_search if context.web_search is not None else WebSearchProvider(context.config)
    return WebResearchAgent(provider)
