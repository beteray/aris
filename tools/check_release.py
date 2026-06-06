from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from jarvis.backend.orchestrator import create_runtime
from tools.check_phase1 import run_phase1_checks
from tools.check_phase2 import run_phase2_checks


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": "PASS" if self.passed else "FAIL", "details": self.details}


def run_release_checks(root: Path) -> list[Check]:
    phase1_failures = [item.to_dict() for item in run_phase1_checks(root, live_ai=False, gui=False) if not item.passed]
    phase2_failures = [item.to_dict() for item in run_phase2_checks(root, include_phase1=False) if not item.passed]
    results = [
        Check("phase1_regression", not phase1_failures, {"failures": phase1_failures}),
        Check("phase2_regression", not phase2_failures, {"failures": phase2_failures}),
    ]
    with tempfile.TemporaryDirectory(prefix="jarvis-release-") as directory:
        runtime = create_runtime(Path(directory))

        def fail(*_args: object, **_kwargs: object) -> object:
            raise AssertionError("Heavy LLM called by release fast/tool path.")

        runtime.ollama.generate = fail  # type: ignore[method-assign]
        greeting = runtime.handle_chat("witam")
        stop = runtime.handle_chat("Jarvis stop")
        runtime.broker.clear_emergency_stop()
        status = runtime.handle_chat("status")
        runtime.set_mode("ASSIST")
        note = runtime.handle_chat("zapisz notatkę: release test")
        notes = runtime.handle_chat("pokaż notatki")
        multi = runtime.ncu.parse("odpal Alpha i Beta")
        unsupported = runtime.handle_chat("odpal definitely missing release app")
        android = runtime.handle_chat("wyślij to na telefon")
        setup = runtime.setup_assistant.status()
        health = runtime.health_monitor.run_checks().to_dict()
        daily = {
            command: [action.tool_name for action in runtime.ncu.parse(command).actions]
            for command in ["sprawdź system", "pokaż plan", "co dzisiaj nowego", "sprawdź co nie działa"]
        }
        results.extend(
            [
                Check("fast_greeting", greeting.get("llm_called") is False and greeting.get("latency_ms", 9999) < 300, greeting),
                Check("emergency_stop", stop.get("llm_called") is False and stop.get("status") == "STOPPED", stop),
                Check("useful_status", status.get("fast_path") is True and "Ollama:" in status.get("message", ""), status),
                Check("notes_work", note.get("status") == "SUCCESS" and notes.get("status") == "SUCCESS", {"note": note, "notes": notes}),
                Check("ncu_multi_command", len(multi.actions) == 2 and all(action.tool_name == "app.launch" for action in multi.actions), multi.to_dict()),
                Check("unsupported_honest", unsupported.get("status") == "PARTIAL" and "Nie znalazłem aplikacji" in unsupported.get("message", ""), unsupported),
                Check("app_launch_brokered", all(action.tool_name == "app.launch" for action in multi.actions), multi.to_dict()),
                Check("android_honest", android.get("status") in {"CLARIFICATION_NEEDED", "PARTIAL", "NOT_CONFIGURED"}, android),
                Check("setup_honest", bool(setup.get("components")) and setup.get("installs_silently") is False, setup),
                Check(
                    "health_honest",
                    bool(health.get("checks"))
                    and all(item.get("status") in {"WORKING", "PARTIAL", "NOT_CONFIGURED", "DISABLED", "ERROR", "COMING_SOON", "UNSUPPORTED"} for item in health["checks"]),
                    health,
                ),
                Check(
                    "daily_routes",
                    daily == {
                        "sprawdź system": ["system.status"],
                        "pokaż plan": ["today.next_step"],
                        "co dzisiaj nowego": ["browser.search"],
                        "sprawdź co nie działa": ["self_repair.plan"],
                    },
                    daily,
                ),
            ]
        )
        try:
            os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
            from PySide6.QtWidgets import QApplication
            from jarvis.gui.main_window import MainWindow

            app = QApplication.instance() or QApplication([])
            window = MainWindow(runtime)
            simple = window.tabs.isTabVisible(0) and all(not window.tabs.isTabVisible(index) for index in range(1, window.tabs.count()))
            details = {"tab_count": window.tabs.count(), "advanced_visible": window.advanced_visible, "title": window.windowTitle()}
            window.close()
            app.processEvents()
            results.append(Check("simple_assistant_ui", simple and window.advanced_visible is False, details))
        except Exception as exc:
            results.append(Check("simple_assistant_ui", False, {"error": str(exc)}))
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Check Jarvis Useful Release v0.1 acceptance.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    checks = run_release_checks(Path(args.root).resolve())
    failed = [check for check in checks if not check.passed]
    payload = {"overall_status": "PASS" if not failed else "FAIL", "passed": len(checks) - len(failed), "total": len(checks), "checks": [check.to_dict() for check in checks]}
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"Jarvis Useful Release v0.1: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for check in checks:
            print(f"[{'PASS' if check.passed else 'FAIL'}] {check.name}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
