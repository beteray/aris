from __future__ import annotations

import argparse
import json
import sys
import tempfile
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from jarvis.backend.orchestrator import create_runtime


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": "PASS" if self.passed else "FAIL", "details": self.details}


class _SearxHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        payload = json.dumps(
            {
                "results": [
                    {
                        "title": "Current test result",
                        "url": "https://example.com/current",
                        "content": "A result returned by the local fake SearXNG server.",
                        "engine": "checker",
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


def run_web_search_checks(root: Path) -> list[Check]:
    del root
    with tempfile.TemporaryDirectory(prefix="jarvis-web-search-") as directory:
        runtime = create_runtime(Path(directory))
        with patch("jarvis.tools.web_tools.webbrowser.open", side_effect=AssertionError("web.search opened browser")):
            fallback = runtime.broker.execute("web.search", args={"query": "GTA 6"})
        news = runtime.ncu.parse("co dzisiaj nowego?")
        fact = runtime.ncu.parse("czy to prawda?")
        health = runtime.web_search.health_check().to_dict()
        setup = runtime.setup_assistant.status()["components"]["searxng"]
        runtime.set_mode("ASSIST")
        runtime.handle_chat("zapisz notatkę: checker")
        notes = runtime.handle_chat("pokaż notatki")
        stop = runtime.handle_chat("Jarvis stop")
        server = ThreadingHTTPServer(("127.0.0.1", 0), _SearxHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        configured_root = Path(directory) / "configured"
        (configured_root / "data").mkdir(parents=True)
        (configured_root / "data" / "config.json").write_text(
            json.dumps({"web_search": {"provider": "searxng", "searxng_url": f"http://127.0.0.1:{server.server_port}"}}),
            encoding="utf-8",
        )
        try:
            configured = create_runtime(configured_root)
            parsed_search = configured.broker.execute("web.search", args={"query": "current test"})
            configured_health = configured.web_search.health_check().to_dict()
        finally:
            server.shutdown()
            thread.join(timeout=2)
        return [
            Check("web_tools_registered", {"web.search", "web.research", "browser.open_search", "news.summary", "fact_check", "research.summary"} <= runtime.tools.names(), {"tools": sorted(runtime.tools.names())}),
            Check("missing_provider_honest", fallback.status.value == "NOT_CONFIGURED" and fallback.data.get("summary_generated") is False and fallback.data.get("browser_opened") is False, fallback.to_dict()),
            Check("news_routes_before_llm", bool(news.actions) and news.actions[0].tool_name == "news.summary", news.to_dict()),
            Check("fact_check_routes_before_llm", bool(fact.actions) and fact.actions[0].tool_name == "fact_check", fact.to_dict()),
            Check("web_health_honest", health["status"] == "NOT_CONFIGURED" and health["details"]["provider"] == "browser_fallback", health),
            Check("setup_guidance", setup["provider"] == "browser_fallback" and bool(setup["test_command"]), setup),
            Check("daily_notes_readable", "checker" in notes["message"] and "Wykonuję plan" not in notes["message"], notes),
            Check("polish_emergency_stop", stop["message"] == "Zatrzymuję. Tryb SAFE aktywny.", stop),
            Check(
                "mock_searxng_parses",
                parsed_search.status.value == "SUCCESS"
                and parsed_search.data.get("results", [{}])[0].get("url") == "https://example.com/current",
                parsed_search.to_dict(),
            ),
            Check("successful_search_updates_health", configured_health["status"] == "WORKING", configured_health),
        ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Check Daily UX and honest Web/Search behavior.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    checks = run_web_search_checks(Path(args.root).resolve())
    failed = [check for check in checks if not check.passed]
    payload = {"overall_status": "PASS" if not failed else "FAIL", "passed": len(checks) - len(failed), "total": len(checks), "checks": [check.to_dict() for check in checks]}
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"Daily UX + Web Search: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for check in checks:
            print(f"[{'PASS' if check.passed else 'FAIL'}] {check.name}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
