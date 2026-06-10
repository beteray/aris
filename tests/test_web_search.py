from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from jarvis.backend.orchestrator import create_runtime
from jarvis.internet.web_search import WebSearchError


class _SearxHandler(BaseHTTPRequestHandler):
    results: list[dict[str, object]] = []

    def do_GET(self) -> None:  # noqa: N802
        payload = json.dumps({"results": self.results}, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format: str, *args: object) -> None:
        return


@pytest.fixture
def searxng_url() -> str:
    _SearxHandler.results = [
        {
            "title": "GTA 6 latest update",
            "url": "https://example.com/gta6",
            "content": "Current public update about GTA 6.",
            "engine": "example",
        }
    ]
    server = ThreadingHTTPServer(("127.0.0.1", 0), _SearxHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        thread.join(timeout=2)


def _runtime(root: Path, searxng_url: str = ""):
    data = root / "data"
    data.mkdir(parents=True, exist_ok=True)
    (data / "config.json").write_text(
        json.dumps({"web_search": {"provider": "searxng", "searxng_url": searxng_url, "timeout_seconds": 2}}),
        encoding="utf-8",
    )
    return create_runtime(root)


def test_provider_config_and_mock_searxng_response_parse(tmp_path: Path, searxng_url: str) -> None:
    runtime = _runtime(tmp_path, searxng_url)
    result = runtime.broker.execute("web.search", args={"query": "GTA 6"})
    assert result.status.value == "SUCCESS"
    assert result.data["provider"] == "searxng"
    assert result.data["results"][0]["url"] == "https://example.com/gta6"
    assert runtime.web_search.health_check().status.value == "WORKING"


def test_missing_provider_is_honest_and_browser_fallback_does_not_fake_summary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    runtime = _runtime(tmp_path)
    opened: list[str] = []
    monkeypatch.setattr("jarvis.tools.web_tools.webbrowser.open", lambda url, new=0: opened.append(url) or True)
    result = runtime.broker.execute("web.search", args={"query": "current news"})
    assert result.status.value == "NOT_CONFIGURED"
    assert result.data["provider"] == "browser_fallback"
    assert result.data["summary_generated"] is False
    assert result.data["results"] == []
    assert result.data["browser_opened"] is False
    assert result.data["suggested_tool"] == "browser.open_search"
    assert opened == []


def test_empty_results_are_reported_without_invention(tmp_path: Path, searxng_url: str) -> None:
    _SearxHandler.results = []
    runtime = _runtime(tmp_path, searxng_url)
    result = runtime.broker.execute("news.summary", args={"query": "nothing"})
    assert result.status.value == "SUCCESS"
    assert result.data["results"] == []
    assert "Nie znalazłem" in result.message


def test_provider_timeout_is_reported_as_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    runtime = _runtime(tmp_path, "http://127.0.0.1:1")
    monkeypatch.setattr("jarvis.internet.web_search.urllib.request.urlopen", lambda *_args, **_kwargs: (_ for _ in ()).throw(TimeoutError("timeout")))
    with pytest.raises(WebSearchError, match="timeout"):
        runtime.web_search.search("fresh query")
    assert runtime.web_search.health_check().status.value == "ERROR"


def test_news_and_fresh_queries_route_before_llm(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    runtime = _runtime(tmp_path)
    monkeypatch.setattr("jarvis.tools.web_tools.webbrowser.open", lambda *_args, **_kwargs: False)
    assert runtime.ncu.parse("co dzisiaj nowego?").actions[0].tool_name == "news.summary"
    assert runtime.ncu.parse("sprawdź newsy o GTA 6").actions[0].tool_name == "news.summary"
    assert runtime.ncu.parse("sprawdź w internecie GTA 6").actions[0].tool_name == "browser.search"
    assert runtime.ncu.parse("czy to prawda?").actions[0].tool_name == "fact_check"
    assert runtime.ncu.parse("jaka jest aktualna wersja Pythona?").actions[0].tool_name == "web.search"
    runtime.ollama.generate = lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("LLM called"))  # type: ignore[method-assign]
    answer = runtime.handle_chat("co dzisiaj nowego?")
    assert answer["llm_called"] is False
    assert answer["status"] == "PARTIAL"


def test_daily_note_stop_and_self_repair_messages_are_concrete(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    empty = runtime.handle_chat("pokaż notatki")
    assert empty["message"] == "Nie masz jeszcze zapisanych notatek."
    runtime.set_mode("ASSIST")
    saved = runtime.handle_chat("zapisz notatkę: test Jarvisa")
    listed = runtime.handle_chat("pokaż notatki")
    assert saved["message"] == "Zapisuję notatkę."
    assert "test Jarvisa" in listed["message"]
    assert runtime.handle_chat("Jarvis stop")["message"] == "Zatrzymuję. Tryb SAFE aktywny."
    runtime.broker.clear_emergency_stop()
    repair = runtime.handle_chat("sprawdź co nie działa")
    assert "Działa:" in repair["message"]
    assert "Nie skonfigurowano:" in repair["message"]


def test_health_and_setup_expose_web_search_state(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    health = {item.name: item for item in runtime.health_monitor.run_checks().checks}
    assert health["web_search"].status.value == "NOT_CONFIGURED"
    assert health["web_search"].details["provider"] == "browser_fallback"
    setup = runtime.setup_assistant.status()["components"]["searxng"]
    assert setup["provider"] == "browser_fallback"
    assert setup["browser_fallback_available"] is True
