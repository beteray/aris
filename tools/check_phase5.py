from __future__ import annotations

import argparse
import json
import sys
import tempfile
import threading
from unittest.mock import patch
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from jarvis.backend.action_types import ActionStatus
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.status import FeatureStatus
from tools.check_phase1 import run_phase1_checks
from tools.check_phase2 import run_phase2_checks
from tools.check_phase3 import run_phase3_checks
from tools.check_phase4 import run_phase4_checks


PHASE5_TOOLS = {
    "screen.status",
    "screen.active_window",
    "screen.screenshot_request",
    "screen.explain_visible_error",
    "browser.search",
    "browser.page_read",
    "browser.extract_links",
    "browser.research",
    "coding.project_info",
    "coding.read_logs",
    "coding.check_requirements",
    "coding.run_tests",
    "backup.create",
    "backup.restore",
}


@dataclass
class Phase5Check:
    name: str
    passed: bool
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "status": "PASS" if self.passed else "FAIL",
            "message": self.message,
            "details": self.details,
        }


def _record(results: list[Phase5Check], name: str, passed: bool, message: str, **details: Any) -> None:
    results.append(Phase5Check(name=name, passed=passed, message=message, details=details))


def _new_runtime_root() -> tempfile.TemporaryDirectory[str]:
    return tempfile.TemporaryDirectory(prefix="jarvis_phase5_")


def _write_config(root: Path, config: dict[str, object]) -> None:
    data_dir = root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "config.json").write_text(json.dumps(config), encoding="utf-8")


class _ResearchHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/search":
            query = parse_qs(parsed.query).get("q", [""])[0]
            payload = {
                "results": [
                    {
                        "title": f"Result for {query}",
                        "url": f"http://{self.server.server_address[0]}:{self.server.server_address[1]}/page",
                        "content": "Local deterministic search result.",
                    }
                ]
            }
            self._send_json(payload)
            return
        if parsed.path == "/page":
            html = """
            <html><head><title>Phase 5 Page</title></head>
            <body><main><h1>Phase 5 Browser Page</h1>
            <p>This page proves page_read can extract real text.</p>
            <a href="/next" title="Next link">Next</a></main></body></html>
            """
            self.send_response(200)
            self.send_header("content-type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(html.encode("utf-8"))
            return
        self.send_response(404)
        self.end_headers()

    def _send_json(self, payload: dict[str, Any]) -> None:
        data = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class _LocalResearchServer:
    def __enter__(self) -> str:
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _ResearchHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        host, port = self.server.server_address
        return f"http://{host}:{port}"

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)


def _check_previous_phases(root: Path, results: list[Phase5Check], include_previous: bool) -> None:
    if not include_previous:
        _record(results, "phase5_previous_phase_regression", True, "Previous phase regression checks skipped by flag.")
        return
    phase1_failures = [item.to_dict() for item in run_phase1_checks(root, live_ai=False, gui=False) if not item.passed]
    phase2_failures = [item.to_dict() for item in run_phase2_checks(root) if not item.passed]
    phase3_failures = [item.to_dict() for item in run_phase3_checks(root, include_previous=False) if not item.passed]
    phase4_failures = [item.to_dict() for item in run_phase4_checks(root, include_previous=False) if not item.passed]
    failures = {
        "phase1": phase1_failures,
        "phase2": phase2_failures,
        "phase3": phase3_failures,
        "phase4": phase4_failures,
    }
    _record(
        results,
        "phase5_previous_phase_regression",
        not any(failures.values()),
        "Phase 1 through Phase 4 still pass." if not any(failures.values()) else "Previous phase regression check failed.",
        failures=failures,
    )


def _check_registry_and_health(results: list[Phase5Check]) -> None:
    with _new_runtime_root() as tmp:
        runtime = create_runtime(Path(tmp))
        missing_tools = sorted(PHASE5_TOOLS - runtime.tools.names())
        health = {check.name: check.to_dict() for check in runtime.health_monitor.run_checks().checks}
        file_status = health.get("file_manager", {}).get("status")
        screen_status = health.get("screen_reader", {}).get("status")
        _record(
            results,
            "phase5_registry_and_health",
            not missing_tools
            and file_status == FeatureStatus.WORKING.value
            and screen_status == FeatureStatus.PARTIAL.value,
            "Phase 5 tools are registered; file manager is working and screen reader is honest PARTIAL.",
            missing_tools=missing_tools,
            file_status=file_status,
            screen_status=screen_status,
        )


def _check_screen_tools(results: list[Phase5Check]) -> None:
    with _new_runtime_root() as tmp:
        runtime = create_runtime(Path(tmp))
        status = runtime.broker.execute("screen.status")
        active = runtime.broker.execute("screen.active_window")
        explain = runtime.broker.execute("screen.explain_visible_error")
        blocked = runtime.broker.execute("screen.screenshot_request")
        runtime.set_mode("CONTROL")
        needs_confirmation = runtime.broker.execute("screen.screenshot_request")
        confirmed = runtime.broker.execute(
            "screen.screenshot_request",
            confirmed=True,
            confirmation_kind="popup",
        )
        _record(
            results,
            "phase5_screen_safety",
            status.status == ActionStatus.SUCCESS
            and status.data.get("screenshot_capture") == FeatureStatus.NOT_CONFIGURED.value
            and active.status in {ActionStatus.SUCCESS, ActionStatus.NOT_CONFIGURED}
            and explain.status == ActionStatus.NOT_CONFIGURED
            and blocked.status == ActionStatus.BLOCKED
            and needs_confirmation.status == ActionStatus.NEEDS_CONFIRMATION
            and confirmed.status == ActionStatus.NOT_CONFIGURED
            and confirmed.data.get("screenshot_captured") is False,
            "Screen tools report status honestly and screenshot requests cannot run silently.",
            status=status.to_dict(),
            active=active.to_dict(),
            explain=explain.to_dict(),
            blocked=blocked.to_dict(),
            needs_confirmation=needs_confirmation.to_dict(),
            confirmed=confirmed.to_dict(),
        )


def _check_browser_tools(results: list[Phase5Check]) -> None:
    with _new_runtime_root() as tmp:
        runtime = create_runtime(Path(tmp))
        unconfigured = runtime.broker.execute("browser.search", args={"query": "phase five"})

    with _new_runtime_root() as tmp, _LocalResearchServer() as server_url:
        root = Path(tmp)
        _write_config(root, {"web_search": {"searxng_url": server_url}})
        runtime = create_runtime(root)
        page_url = f"{server_url}/page"
        search = runtime.broker.execute("browser.search", args={"query": "phase five", "limit": 1})
        with patch("jarvis.internet.page_reader.validate_public_url", side_effect=lambda url: url), patch(
            "jarvis.tools.browser_research.validate_public_url", side_effect=lambda url: url
        ):
            page = runtime.broker.execute("browser.page_read", args={"url": page_url, "max_chars": 500})
            links = runtime.broker.execute("browser.extract_links", args={"url": page_url})
        research = runtime.broker.execute("browser.research", args={"query": "phase five", "limit": 1})
        _record(
            results,
            "phase5_browser_research",
            unconfigured.status == ActionStatus.NOT_CONFIGURED
            and search.status == ActionStatus.SUCCESS
            and search.data.get("provider") == "searxng"
            and search.data.get("results", [])[0]["title"] == "Result for phase five"
            and page.status == ActionStatus.SUCCESS
            and "Phase 5 Browser Page" in page.data.get("text", "")
            and links.status == ActionStatus.SUCCESS
            and links.data.get("links", [])[0]["url"].endswith("/next")
            and research.status == ActionStatus.SUCCESS
            and research.data.get("provider") == "searxng",
            "Browser tools use configured SearXNG and explicit page URLs; unconfigured search stays NOT_CONFIGURED.",
            unconfigured=unconfigured.to_dict(),
            search=search.to_dict(),
            page=page.to_dict(),
            links=links.to_dict(),
            research=research.to_dict(),
        )


def _check_coding_tools(results: list[Phase5Check]) -> None:
    with _new_runtime_root() as tmp:
        root = Path(tmp)
        tests_dir = root / "tests"
        tests_dir.mkdir()
        test_file = tests_dir / "test_phase5_smoke.py"
        test_file.write_text("def test_smoke():\n    assert True\n", encoding="utf-8")
        runtime = create_runtime(root)
        project = runtime.broker.execute("coding.project_info")
        logs = runtime.broker.execute("coding.read_logs", args={"stream": "actions", "limit": 5})
        requirements = runtime.broker.execute("coding.check_requirements")
        blocked = runtime.broker.execute("coding.run_tests", args={"target": "tests/test_phase5_smoke.py"})
        runtime.set_mode("CONTROL")
        needs_confirmation = runtime.broker.execute("coding.run_tests", args={"target": "tests/test_phase5_smoke.py"})
        confirmed = runtime.broker.execute(
            "coding.run_tests",
            args={"target": "tests/test_phase5_smoke.py", "timeout_seconds": 60},
            confirmed=True,
            confirmation_kind="voice",
        )
        _record(
            results,
            "phase5_coding_tools",
            project.status == ActionStatus.SUCCESS
            and logs.status == ActionStatus.SUCCESS
            and requirements.status == ActionStatus.SUCCESS
            and blocked.status == ActionStatus.BLOCKED
            and needs_confirmation.status == ActionStatus.NEEDS_CONFIRMATION
            and confirmed.status == ActionStatus.SUCCESS,
            "Coding tools read project/log data, pip check works, and pytest is confirmation-gated.",
            project=project.to_dict(),
            logs=logs.to_dict(),
            requirements=requirements.to_dict(),
            blocked=blocked.to_dict(),
            needs_confirmation=needs_confirmation.to_dict(),
            confirmed=confirmed.to_dict(),
        )


def _check_file_backup_and_ncu(results: list[Phase5Check]) -> None:
    with _new_runtime_root() as tmp:
        root = Path(tmp)
        work = root / "workspace"
        work.mkdir()
        _write_config(root, {"allowed_folders": [str(work)]})
        runtime = create_runtime(root)
        runtime.set_mode("ASSIST")
        created = runtime.broker.execute(
            "files.create_text_file",
            args={"path": str(work / "note.txt"), "content": "original"},
        )
        preview = runtime.broker.execute("files.preview_text", args={"path": str(work / "note.txt")})
        blocked = runtime.broker.execute("backup.create", args={"path": str(work / "note.txt")})
        runtime.set_mode("CONTROL")
        needs_confirmation = runtime.broker.execute("backup.create", args={"path": str(work / "note.txt")})
        backup = runtime.broker.execute(
            "backup.create",
            args={"path": str(work / "note.txt")},
            confirmed=True,
            confirmation_kind="voice",
        )
        (work / "note.txt").write_text("changed", encoding="utf-8")
        restored = runtime.broker.execute(
            "backup.restore",
            args={"backup_path": backup.data.get("path"), "destination": str(work / "note.txt")},
            confirmed=True,
            confirmation_kind="voice",
        )
        browser = runtime.ncu.parse("wyszukaj w sieci Jarvis")
        screen = runtime.ncu.parse("co jest na ekranie")
        project = runtime.ncu.parse("status projektu")
        _record(
            results,
            "phase5_file_backup_and_ncu",
            created.status == ActionStatus.SUCCESS
            and preview.status == ActionStatus.SUCCESS
            and blocked.status == ActionStatus.BLOCKED
            and needs_confirmation.status == ActionStatus.NEEDS_CONFIRMATION
            and backup.status == ActionStatus.SUCCESS
            and restored.status == ActionStatus.SUCCESS
            and (work / "note.txt").read_text(encoding="utf-8") == "original"
            and browser.actions[0].tool_name == "browser.search"
            and screen.actions[0].tool_name == "screen.explain_visible_error"
            and project.actions[0].tool_name == "coding.project_info",
            "Safe file manager remains real; backup create/restore are confirmation-gated; Phase 5 NCU routes are brokered.",
            created=created.to_dict(),
            preview=preview.to_dict(),
            blocked=blocked.to_dict(),
            needs_confirmation=needs_confirmation.to_dict(),
            backup=backup.to_dict(),
            restored=restored.to_dict(),
            browser=browser.to_dict(),
            screen=screen.to_dict(),
            project=project.to_dict(),
        )


def run_phase5_checks(root: Path, include_previous: bool = True) -> list[Phase5Check]:
    results: list[Phase5Check] = []
    _check_previous_phases(root, results, include_previous=include_previous)
    _check_registry_and_health(results)
    _check_screen_tools(results)
    _check_browser_tools(results)
    _check_coding_tools(results)
    _check_file_backup_and_ncu(results)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Jarvis Phase 5 workspace acceptance checks.")
    parser.add_argument("--root", default=".", help="Project root. Defaults to current directory.")
    parser.add_argument("--json", action="store_true", help="Print JSON instead of a text table.")
    parser.add_argument("--skip-previous", action="store_true", help="Skip Phase 1/2/3/4 regression checks.")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    results = run_phase5_checks(root, include_previous=not args.skip_previous)
    failed = [item for item in results if not item.passed]
    payload = {
        "phase": "Phase 5",
        "overall_status": "PASS" if not failed else "FAIL",
        "passed": len(results) - len(failed),
        "total": len(results),
        "checks": [item.to_dict() for item in results],
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"Jarvis Phase 5 acceptance: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for item in results:
            marker = "PASS" if item.passed else "FAIL"
            print(f"[{marker}] {item.name}: {item.message}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
