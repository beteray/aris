from __future__ import annotations

import urllib.parse
import urllib.request
from dataclasses import dataclass
from html.parser import HTMLParser


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.casefold() in {"script", "style", "noscript"}:
            self.skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.casefold() in {"script", "style", "noscript"} and self.skip_depth:
            self.skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if not self.skip_depth:
            clean = " ".join(data.split())
            if clean:
                self.parts.append(clean)


@dataclass(frozen=True)
class PageReadResult:
    url: str
    text: str
    content_type: str
    partial: bool

    def to_dict(self) -> dict[str, object]:
        return {"url": self.url, "text": self.text, "content_type": self.content_type, "partial": self.partial}


def read_public_page(url: str, timeout: int = 12, max_bytes: int = 1_000_000, max_chars: int = 8000) -> PageReadResult:
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Only public http/https URLs are allowed.")
    request = urllib.request.Request(url, headers={"User-Agent": "JarvisPageReader/0.1"})
    with urllib.request.urlopen(request, timeout=max(1, min(timeout, 30))) as response:
        content_type = str(response.headers.get("content-type", "")).casefold()
        if content_type and not any(kind in content_type for kind in {"text/", "application/xhtml+xml"}):
            raise ValueError(f"Binary or unsupported content type: {content_type}")
        raw = response.read(max(1, min(max_bytes, 2_000_000)) + 1)
    partial = len(raw) > max_bytes
    html = raw[:max_bytes].decode("utf-8", errors="replace")
    parser = _TextExtractor()
    parser.feed(html)
    text = " ".join(parser.parts)
    if len(text) > max_chars:
        text = text[:max_chars]
        partial = True
    return PageReadResult(url=url, text=text, content_type=content_type, partial=partial)

