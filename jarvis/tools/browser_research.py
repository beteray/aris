from __future__ import annotations

import urllib.parse
import urllib.request
from html.parser import HTMLParser
from typing import Any

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.tool_registry import ToolContext
from jarvis.internet.web_search import WebSearchProvider
from jarvis.internet.page_reader import read_public_page
from jarvis.internet.web_search import WebSearchError, WebSearchNotConfigured


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {"script", "style", "noscript"}:
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "noscript"} and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        clean = " ".join(data.split())
        if clean:
            self.parts.append(clean)

    def text(self, max_chars: int) -> str:
        return " ".join(self.parts)[:max(1, min(max_chars, 50_000))]


class _LinkExtractor(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__()
        self.base_url = base_url
        self.links: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        values = dict(attrs)
        href = values.get("href")
        if not href:
            return
        self.links.append(
            {
                "url": urllib.parse.urljoin(self.base_url, href),
                "text": " ".join(str(values.get("title") or "").split()),
            }
        )


def _fetch_url(url: str, max_bytes: int = 1_000_000) -> tuple[str, str]:
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Only full http/https URLs are allowed.")
    request = urllib.request.Request(url, headers={"User-Agent": "JarvisPhase5/1.0"})
    with urllib.request.urlopen(request, timeout=15) as response:
        content_type = response.headers.get("content-type", "")
        raw = response.read(max(1, min(max_bytes, 5_000_000)))
    return raw.decode("utf-8", errors="replace"), content_type


def browser_search_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    query = str(args.get("query", "")).strip()
    if not query:
        return ToolExecution.error("Missing required argument: query")
    provider = WebSearchProvider(context.config)
    try:
        results = provider.search(query, limit=int(args.get("limit", 5)))
    except WebSearchNotConfigured as exc:
        return ToolExecution.not_configured(str(exc), data={"provider": "searxng"})
    except (WebSearchError, Exception) as exc:
        return ToolExecution.error(str(exc), data={"provider": "searxng"})
    return ToolExecution.success(
        "Browser search completed through configured SearXNG.",
        data={"query": query, "results": [result.to_dict() for result in results], "provider": "searxng"},
        verification={"verified": True, "provider": "searxng", "count": len(results)},
    )


def browser_page_read_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    url = str(args.get("url", "")).strip()
    if not url:
        return ToolExecution.error("Missing required argument: url")
    try:
        page = read_public_page(url, max_chars=int(args.get("max_chars", 4000)))
    except ValueError as exc:
        return ToolExecution.error(str(exc))
    except Exception as exc:
        return ToolExecution.error(f"Could not read page: {exc}")
    return ToolExecution.success(
        "Page read completed.",
        data={"url": url, "content_type": page.content_type, "text": page.text, "truncated": page.partial},
        verification={"verified": True, "text_chars": len(page.text)},
    )


def browser_extract_links_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    url = str(args.get("url", "")).strip()
    if not url:
        return ToolExecution.error("Missing required argument: url")
    try:
        html, _content_type = _fetch_url(url)
    except ValueError as exc:
        return ToolExecution.error(str(exc))
    except Exception as exc:
        return ToolExecution.error(f"Could not read page links: {exc}")
    parser = _LinkExtractor(base_url=url)
    parser.feed(html)
    limit = max(1, min(int(args.get("limit", 20)), 100))
    return ToolExecution.success(
        "Page links extracted.",
        data={"url": url, "links": parser.links[:limit], "count": min(len(parser.links), limit)},
        verification={"verified": True, "count": min(len(parser.links), limit)},
    )


def browser_research_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    query = str(args.get("query", "")).strip()
    if not query:
        return ToolExecution.error("Missing required argument: query")
    provider = WebSearchProvider(context.config)
    try:
        results = provider.search(query, limit=int(args.get("limit", 5)))
    except WebSearchNotConfigured as exc:
        return ToolExecution.not_configured(str(exc), data={"provider": "searxng"})
    except (WebSearchError, Exception) as exc:
        return ToolExecution.error(str(exc), data={"provider": "searxng"})
    payload = [result.to_dict() for result in results]
    return ToolExecution.success(
        "Research search completed through configured SearXNG.",
        data={
            "query": query,
            "provider": "searxng",
            "results": payload,
            "summary": "Search results collected. Page interpretation is not fabricated.",
        },
        verification={"verified": True, "provider": "searxng", "count": len(payload)},
    )
