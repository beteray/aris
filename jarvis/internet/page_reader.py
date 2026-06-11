from __future__ import annotations

import ipaddress
import socket
import urllib.parse
import urllib.request
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any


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


def validate_public_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url.strip())
    if is_obviously_unsafe_url(url):
        raise ValueError("Blocked unsafe/private address.")
    try:
        addresses = {
            item[4][0].split("%", 1)[0]
            for item in socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
        }
    except socket.gaierror as exc:
        raise ValueError(f"Could not resolve page host: {parsed.hostname}") from exc
    if not addresses:
        raise ValueError(f"Could not resolve page host: {parsed.hostname}")
    for address in addresses:
        ip = ipaddress.ip_address(address)
        if not ip.is_global:
            raise ValueError("Blocked unsafe/private address.")
    return url.strip()


def is_obviously_unsafe_url(url: str) -> bool:
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return True
    if parsed.username or parsed.password:
        return True
    hostname = parsed.hostname.casefold().rstrip(".")
    if hostname == "localhost" or hostname.endswith((".localhost", ".local", ".internal")):
        return True
    try:
        return not ipaddress.ip_address(hostname.split("%", 1)[0]).is_global
    except ValueError:
        return False


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> urllib.request.Request | None:
        validate_public_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def open_public_url(request: urllib.request.Request, timeout: int) -> Any:
    validate_public_url(request.full_url)
    opener = urllib.request.build_opener(_SafeRedirectHandler())
    return opener.open(request, timeout=timeout)


def read_public_page(url: str, timeout: int = 12, max_bytes: int = 1_000_000, max_chars: int = 8000) -> PageReadResult:
    safe_url = validate_public_url(url)
    request = urllib.request.Request(safe_url, headers={"User-Agent": "JarvisPageReader/0.1"})
    with open_public_url(request, timeout=max(1, min(timeout, 30))) as response:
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
    return PageReadResult(url=safe_url, text=text, content_type=content_type, partial=partial)
