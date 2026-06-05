from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from jarvis.backend.action_types import ActionStatus
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.permissions import RiskLevel
from jarvis.backend.status import FeatureStatus


PHASE1_FILES = [
    "requirements.txt",
    "pyproject.toml",
    "README.md",
    "run_dev.bat",
    "install_windows.bat",
    "jarvis/app/main.py",
    "jarvis/backend/config.py",
    "jarvis/backend/logger.py",
    "jarvis/backend/server.py",
    "jarvis/backend/orchestrator.py",
    "jarvis/backend/permissions.py",
    "jarvis/backend/action_broker.py",
    "jarvis/backend/tool_registry.py",
    "jarvis/backend/connector_registry.py",
    "jarvis/backend/plugin_manager.py",
    "jarvis/backend/memory.py",
    "jarvis/backend/health_monitor.py",
    "jarvis/gui/main_window.py",
    "jarvis/gui/tray_agent.py",
    "jarvis/gui/command_palette.py",
    "jarvis/gui/health_screen.py",
    "jarvis/ai/llm_client.py",
    "jarvis/ai/ollama_client.py",
    "jarvis/voice/voice_input.py",
    "jarvis/voice/voice_output.py",
    "jarvis/voice/voice_command_router.py",
    "jarvis/internet/web_search.py",
    "jarvis/connectors/windows_connector.py",
    "jarvis/connectors/browser_connector.py",
    "jarvis/connectors/android_connector.py",
    "jarvis/tools/system_status.py",
    "jarvis/tools/notes.py",
    "jarvis/tools/app_control.py",
    "jarvis/tools/browser_control.py",
    "jarvis/tools/android_notifications.py",
    "jarvis/tools/register.py",
    "tests/test_permissions.py",
    "tests/test_action_broker.py",
    "tests/test_connectors.py",
    "tests/test_health.py",
]

PHASE1_TOOLS = {
    "system.status",
    "notes.create",
    "notes.list",
    "app.launch",
    "browser.open_url",
    "android.ntfy_send",
}

PHASE1_CONNECTORS = {"windows", "browser", "android_ntfy"}
HONEST_EXTERNAL_STATUSES = {FeatureStatus.WORKING, FeatureStatus.NOT_CONFIGURED, FeatureStatus.ERROR}


@dataclass
class Phase1Check:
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


def _record(results: list[Phase1Check], name: str, passed: bool, message: str, **details: Any) -> None:
    results.append(Phase1Check(name=name, passed=passed, message=message, details=details))


def _status_lookup(runtime: Any) -> dict[str, Any]:
    report = runtime.health_monitor.run_checks()
    return {check.name: check for check in report.checks}


def _check_project_files(root: Path, results: list[Phase1Check]) -> None:
    missing = [path for path in PHASE1_FILES if not (root / path).exists()]
    _record(
        results,
        "phase1_project_files",
        not missing,
        "Phase 1 project files are present." if not missing else "Some Phase 1 files are missing.",
        missing=missing,
    )


def _check_runtime_core(root: Path, results: list[Phase1Check]) -> None:
    runtime = create_runtime(root)
    checks = _status_lookup(runtime)
    essentials = ["permissions", "action_broker", "database", "tools", "windows", "browser"]
    failing = [
        name
        for name in essentials
        if name not in checks or checks[name].status != FeatureStatus.WORKING
    ]
    _record(
        results,
        "phase1_core_health",
        not failing,
        "Core health checks are working." if not failing else "Core health checks are not all working.",
        failing=failing,
    )

    tools = {tool.name for tool in runtime.tools.list_tools()}
    missing_tools = sorted(PHASE1_TOOLS - tools)
    _record(
        results,
        "phase1_tool_registry",
        not missing_tools,
        "Phase 1 tools are registered." if not missing_tools else "Some Phase 1 tools are missing.",
        missing=missing_tools,
    )

    risks = {name: runtime.tools.get(name).risk.value for name in sorted(PHASE1_TOOLS) if runtime.tools.get(name)}
    bad_risk = [name for name, risk in risks.items() if risk not in {item.value for item in RiskLevel}]
    _record(
        results,
        "phase1_tool_risks",
        not bad_risk,
        "Phase 1 tools have explicit risk levels." if not bad_risk else "Some tools have invalid risk levels.",
        risks=risks,
        invalid=bad_risk,
    )

    connectors = {connector.connector_id for connector in runtime.connectors.list_connectors()}
    missing_connectors = sorted(PHASE1_CONNECTORS - connectors)
    _record(
        results,
        "phase1_connector_registry",
        not missing_connectors,
        "Phase 1 connectors are registered." if not missing_connectors else "Some Phase 1 connectors are missing.",
        missing=missing_connectors,
    )

    external = ["ollama", "android_ntfy", "web_search", "voice_input", "voice_output"]
    bad_external = [
        name
        for name in external
        if name not in checks or checks[name].status not in HONEST_EXTERNAL_STATUSES
    ]
    _record(
        results,
        "phase1_external_statuses",
        not bad_external,
        "External/optional modules report honest statuses."
        if not bad_external
        else "Some external/optional modules do not report an honest status.",
        statuses={name: checks[name].status.value for name in external if name in checks},
        failing=bad_external,
    )


def _check_action_broker(results: list[Phase1Check]) -> None:
    with tempfile.TemporaryDirectory(prefix="jarvis_phase1_") as tmp:
        runtime = create_runtime(Path(tmp))

        status = runtime.broker.execute("system.status")
        _record(
            results,
            "phase1_system_status_tool",
            status.status == ActionStatus.SUCCESS and "cpu_percent" in status.data,
            "System status runs through the Action Broker.",
            result=status.to_dict(),
        )

        blocked = runtime.broker.execute("app.launch", args={"app": "notepad"})
        _record(
            results,
            "phase1_safe_mode_blocks_control",
            blocked.status == ActionStatus.BLOCKED,
            "SAFE mode blocks low-risk control actions until ASSIST mode.",
            result=blocked.to_dict(),
        )

        runtime.set_mode("ASSIST")
        note = runtime.broker.execute("notes.create", args={"title": "Phase 1", "content": "Acceptance note"})
        notes = runtime.broker.execute("notes.list", args={"limit": 5})
        _record(
            results,
            "phase1_notes_tool",
            note.status == ActionStatus.SUCCESS
            and notes.status == ActionStatus.SUCCESS
            and any(item.get("title") == "Phase 1" for item in notes.data.get("notes", [])),
            "Notes can be created and listed locally.",
            create_result=note.to_dict(),
            list_result=notes.to_dict(),
        )

        ntfy = runtime.broker.execute("android.ntfy_send", args={"title": "Jarvis", "message": "Phase 1"})
        _record(
            results,
            "phase1_ntfy_honesty",
            ntfy.status in {ActionStatus.SUCCESS, ActionStatus.NOT_CONFIGURED, ActionStatus.ERROR},
            "ntfy send either works or reports configuration/error honestly.",
            result=ntfy.to_dict(),
        )

        emergency = runtime.broker.trigger_emergency_stop(source="phase1_check")
        blocked_after_stop = runtime.broker.execute(
            "notes.create",
            args={"title": "Should not save", "content": "Emergency stop should block this."},
        )
        _record(
            results,
            "phase1_emergency_stop",
            emergency.status == ActionStatus.STOPPED
            and runtime.broker.state.mode.value == "SAFE"
            and blocked_after_stop.status == ActionStatus.BLOCKED,
            "Emergency stop returns to SAFE and blocks non-read-only actions.",
            stop_result=emergency.to_dict(),
            blocked_result=blocked_after_stop.to_dict(),
        )

        log_path = Path(tmp) / "logs" / "actions.jsonl"
        _record(
            results,
            "phase1_action_logging",
            log_path.exists() and "action_result" in log_path.read_text(encoding="utf-8"),
            "Action Broker writes JSONL action logs.",
            path=str(log_path),
        )


def _check_backend_api(root: Path, results: list[Phase1Check]) -> None:
    from jarvis.backend import server

    server._runtime = create_runtime(root)
    health = server.health()
    tools = server.tools()
    _record(
        results,
        "phase1_fastapi_backend",
        isinstance(health, dict)
        and "summary" in health
        and isinstance(tools, list)
        and any(item.get("name") == "system.status" for item in tools),
        "FastAPI app imports and exposes health/tools endpoints.",
        health_summary=health.get("summary") if isinstance(health, dict) else None,
        tool_count=len(tools) if isinstance(tools, list) else None,
    )


def _check_ollama_chat(root: Path, results: list[Phase1Check], live_ai: bool) -> None:
    runtime = create_runtime(root)
    route = runtime.model_router.route("chat")
    if route.selected_model is None:
        _record(
            results,
            "phase1_ollama_chat",
            route.status in {FeatureStatus.NOT_CONFIGURED, FeatureStatus.ERROR},
            "Ollama chat is not configured/running and reports that clearly.",
            route=route.to_dict(),
        )
        return
    if not live_ai:
        _record(
            results,
            "phase1_ollama_chat",
            True,
            "Ollama chat route has a selected model. Live generation skipped by flag.",
            route=route.to_dict(),
        )
        return
    response = runtime.ai_chat("Respond with one short word: OK")
    _record(
        results,
        "phase1_ollama_chat",
        response.get("status") in {"OK", "WORKING"},
        "Ollama chat generated a response." if response.get("status") in {"OK", "WORKING"} else "Ollama chat did not generate successfully.",
        route=route.to_dict(),
        response=response,
    )


def _check_gui_smoke(root: Path, results: list[Phase1Check]) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    try:
        from PySide6.QtWidgets import QApplication

        from jarvis.gui.command_palette import CommandPalette
        from jarvis.gui.main_window import MainWindow
        from jarvis.gui.tray_agent import TrayAgent
    except ImportError as exc:
        _record(results, "phase1_gui_smoke", False, f"PySide6 GUI imports failed: {exc}")
        return

    app = QApplication.instance() or QApplication([])
    runtime = create_runtime(root)
    window = MainWindow(runtime)
    palette = CommandPalette(runtime, window)
    tray = TrayAgent(runtime, window, window.open_command_palette)
    tab_names = [window.tabs.tabText(index) for index in range(window.tabs.count())]
    tool_count = palette.tool_combo.count()
    tray_ok = bool(tray.available and tray.tray is not None) or not tray.available
    passed = all(name in tab_names for name in ["Chat", "Tools", "Android", "Health"]) and tool_count > 0 and tray_ok
    _record(
        results,
        "phase1_gui_smoke",
        passed,
        "GUI, command palette, and tray/fallback construct successfully."
        if passed
        else "GUI smoke check failed.",
        tabs=tab_names,
        palette_tool_count=tool_count,
        tray_available=tray.available,
    )
    window.close()
    palette.close()
    if tray.tray is not None:
        tray.tray.hide()
    app.processEvents()


def run_phase1_checks(root: Path, *, live_ai: bool = True, gui: bool = True) -> list[Phase1Check]:
    results: list[Phase1Check] = []
    _check_project_files(root, results)
    _check_runtime_core(root, results)
    _check_action_broker(results)
    _check_backend_api(root, results)
    _check_ollama_chat(root, results, live_ai=live_ai)
    if gui:
        _check_gui_smoke(root, results)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Jarvis Phase 1 MVP acceptance checks.")
    parser.add_argument("--root", default=".", help="Project root. Defaults to current directory.")
    parser.add_argument("--skip-live-ai", action="store_true", help="Do not run a live Ollama generation test.")
    parser.add_argument("--skip-gui", action="store_true", help="Do not instantiate the PySide6 GUI smoke check.")
    parser.add_argument("--json", action="store_true", help="Print JSON instead of a text table.")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    results = run_phase1_checks(root, live_ai=not args.skip_live_ai, gui=not args.skip_gui)
    failed = [item for item in results if not item.passed]

    payload = {
        "phase": "Phase 1 MVP",
        "overall_status": "PASS" if not failed else "FAIL",
        "passed": len(results) - len(failed),
        "total": len(results),
        "checks": [item.to_dict() for item in results],
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"Jarvis Phase 1 MVP acceptance: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for item in results:
            marker = "PASS" if item.passed else "FAIL"
            print(f"[{marker}] {item.name}: {item.message}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
