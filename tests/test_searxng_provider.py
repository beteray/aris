from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from jarvis.backend.action_types import ActionStatus
from jarvis.backend.config import JarvisConfig
from jarvis.backend.orchestrator import create_runtime
from jarvis.internet.page_reader import PageReadResult, validate_public_url
from jarvis.internet.web_search import SearchResult, WebSearchProvider
from tools.check_live_web_research import run_live_web_research


class _SearxHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        payload = json.dumps(
            {
                "results": [
                    {
                        "title": "Python documentation",
                        "url": "https://docs.python.org/3/",
                        "content": "Official Python documentation.",
                        "engine": "test-engine",
                    }
                ]
            }
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format: str, *args: object) -> None:
        return


@pytest.fixture
def searxng_url() -> str:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _SearxHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        thread.join(timeout=2)


def _runtime(root: Path, url: str = ""):
    data = root / "data"
    data.mkdir(parents=True, exist_ok=True)
    (data / "config.json").write_text(
        json.dumps({"web_search": {"provider": "searxng", "searxng_url": url, "timeout_seconds": 1}}),
        encoding="utf-8",
    )
    return create_runtime(root)


def test_aris_environment_variable_has_precedence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SEARXNG_URL", "http://legacy.example")
    monkeypatch.setenv("ARIS_SEARXNG_URL", "http://preferred.example")
    config = JarvisConfig(tmp_path, {"web_search": {"searxng_url": "http://config.example"}})
    assert config.searxng_url == "http://preferred.example"
    assert config.searxng_config_source == "ARIS_SEARXNG_URL"


def test_empty_environment_variables_fall_back_to_project_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARIS_SEARXNG_URL", "")
    monkeypatch.setenv("SEARXNG_URL", "")
    config = JarvisConfig(tmp_path, {"web_search": {"searxng_url": "http://127.0.0.1:8080"}})
    assert config.searxng_url == "http://127.0.0.1:8080"
    assert config.searxng_config_source == "data/config.json"


def test_missing_provider_is_honest_and_live_checker_skips(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ARIS_SEARXNG_URL", raising=False)
    monkeypatch.delenv("SEARXNG_URL", raising=False)
    runtime = _runtime(tmp_path)
    status = runtime.web_search.provider_status(probe=True)
    result = runtime.broker.execute("web.live_smoke_test")
    checker = run_live_web_research(tmp_path)
    assert status["status"] == "NOT_CONFIGURED"
    assert status["reachable"] is False
    assert result.status == ActionStatus.NOT_CONFIGURED
    assert checker["overall_status"] == "PASS"
    assert checker["live_status"] == "SKIPPED_LIVE"


def test_local_configured_provider_is_probed_but_page_reader_still_blocks_localhost(
    tmp_path: Path, searxng_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("ARIS_SEARXNG_URL", raising=False)
    monkeypatch.delenv("SEARXNG_URL", raising=False)
    runtime = _runtime(tmp_path, searxng_url)
    status = runtime.web_search.provider_status(probe=True)
    assert status["status"] == "OK"
    assert status["reachable"] is True
    assert status["response_time_ms"] is not None
    assert status["engines"] == ["test-engine"]
    with pytest.raises(ValueError, match="unsafe/private"):
        validate_public_url(searxng_url)


def test_unreachable_configured_provider_fails_without_crashing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ARIS_SEARXNG_URL", raising=False)
    monkeypatch.delenv("SEARXNG_URL", raising=False)
    provider = WebSearchProvider(JarvisConfig(tmp_path, {"web_search": {"searxng_url": "http://127.0.0.1:1", "timeout_seconds": 1}}))
    status = provider.provider_status(probe=True)
    assert status["status"] == "FAILED"
    assert status["reachable"] is False
    assert status["error"]
    runtime = _runtime(tmp_path / "runtime", "http://127.0.0.1:1")
    capability = runtime.broker.execute("web.provider_status")
    checker = run_live_web_research(tmp_path / "runtime")
    assert capability.status == ActionStatus.ERROR
    assert checker["overall_status"] == "FAIL"
    assert checker["live_status"] == "FAILED"


def test_invalid_provider_scheme_is_failed_without_reading_local_files(tmp_path: Path) -> None:
    provider = WebSearchProvider(JarvisConfig(tmp_path, {"web_search": {"searxng_url": "file:///etc/passwd"}}))
    status = provider.provider_status(probe=True)
    assert status["status"] == "FAILED"
    assert "http/https" in status["error"]


def test_tools_setup_guidance_and_natural_routes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ARIS_SEARXNG_URL", raising=False)
    monkeypatch.delenv("SEARXNG_URL", raising=False)
    runtime = _runtime(tmp_path)
    required = {"web.provider_status", "web.searxng_status", "web.live_smoke_test", "web.setup_instructions"}
    assert required <= runtime.tools.names()
    setup = runtime.broker.execute("web.setup_instructions")
    assert setup.status == ActionStatus.SUCCESS
    assert setup.data["will_execute"] is False
    assert setup.data["preferred_environment_variable"] == "ARIS_SEARXNG_URL"
    expected = {
        "status internetu": "web.provider_status",
        "sprawdź czy SearXNG działa": "web.searxng_status",
        "jak uruchomić SearXNG": "web.setup_instructions",
        "zrób live test researchu": "web.live_smoke_test",
    }
    for command, capability_id in expected.items():
        assert runtime.aris_core().handle_user_input(command)["capability_id"] == capability_id
    status = runtime.aris_core().handle_user_input("pokaż status")
    diagnostics = runtime.aris_core().handle_user_input("sprawdź co nie działa")
    web_status = next(item for item in status["details"]["components"] if item["id"] == "web_search")
    web_diagnostics = next(item for item in diagnostics["details"]["components"] if item["id"] == "web_search")
    assert "SearXNG: NOT_CONFIGURED" in web_status["message"]
    assert web_diagnostics["details"]["suggested_next_step"]


def test_live_smoke_pass_requires_real_source_urls_and_citations(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path, "http://127.0.0.1:8080")
    runtime.web_search.search = lambda query, limit=None: [  # type: ignore[method-assign]
        SearchResult(
            title="Python documentation",
            url="https://docs.python.org/3/",
            snippet="Official Python documentation.",
            source="docs",
        )
    ]
    runtime.web_search._record_test("WORKING", "")
    runtime.web_research.page_reader = lambda url, max_chars=2400: PageReadResult(  # type: ignore[assignment]
        url=url,
        text="Python documentation describes the language and standard library.",
        content_type="text/html",
        partial=False,
    )
    runtime.web_research.url_validator = lambda url: url  # type: ignore[assignment]
    result = runtime.broker.execute("web.live_smoke_test", args={"query": "Python official documentation"})
    assert result.status == ActionStatus.SUCCESS
    assert result.data["live_status"] == "PASS"
    assert result.data["sources"][0]["url"] == "https://docs.python.org/3/"
    assert result.data["citations"][0]["url"] == "https://docs.python.org/3/"


def test_live_smoke_never_accepts_private_result_as_source_or_citation(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path, "http://127.0.0.1:8080")
    runtime.web_search.search = lambda query, limit=None: [  # type: ignore[method-assign]
        SearchResult(title="Internal", url="http://127.0.0.1/private", snippet="Do not cite.")
    ]
    runtime.web_search._record_test("WORKING", "")
    result = runtime.broker.execute("web.live_research_verify", args={"query": "private result"})
    assert result.status == ActionStatus.PARTIAL
    assert result.data["sources"] == []
    assert result.data["citations"] == []
    assert result.data["live_status"] == "PARTIAL"
