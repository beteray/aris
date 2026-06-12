from __future__ import annotations

import argparse
import json
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from jarvis.ai.natural_command_understanding import NcuAction, ParsedCommand
from jarvis.backend.action_types import ToolExecution
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.permissions import PermissionMode, RiskLevel
from jarvis.backend.tool_registry import ToolSpec
from jarvis.internet.page_reader import validate_public_url


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": "PASS" if self.passed else "FAIL", "details": self.details}


def run_aris_core_checks(_root: Path) -> list[Check]:
    with tempfile.TemporaryDirectory(prefix="aris-core-") as directory:
        runtime = create_runtime(Path(directory))
        core = runtime.aris_core()
        greeting = runtime.handle_user_input("witam", source="cli")
        help_result = runtime.handle_user_input("co możesz zrobić?", source="cli")
        health = runtime.handle_user_input("sprawdź co nie działa", source="cli")
        prefixed_status = runtime.handle_user_input("Aris, pokaż status.", source="cli")
        stop = runtime.handle_user_input("stop", source="cli")
        runtime.broker.clear_emergency_stop()
        routines = core.capabilities.get("routine.list")
        voice = core.capabilities.get("voice.status")

        with patch("jarvis.tools.web_tools.webbrowser.open", side_effect=AssertionError("silent browser open")):
            web = runtime.handle_user_input("jaka jest aktualna wersja Pythona?", source="cli")

        runtime.set_mode("CONTROL")
        executions: list[str] = []
        runtime.tools.register(
            ToolSpec(
                name="aris.confirmation.test",
                description="A.R.I.S. confirmation regression.",
                risk=RiskLevel.MEDIUM_RISK,
                required_mode=PermissionMode.CONTROL,
                handler=lambda _args, _context: executions.append("ran") or ToolExecution.success("ran"),
            )
        )
        parsed = ParsedCommand(
            original_text="confirm regression",
            language="en",
            confidence=1.0,
            goal="test",
            actions=[
                NcuAction(
                    intent="test",
                    target=None,
                    risk=RiskLevel.MEDIUM_RISK.value,
                    requires_confirmation=True,
                    tool_name="aris.confirmation.test",
                    required_confirmation="voice",
                )
            ],
        )
        pending = runtime.action_queue.run_parsed_command(parsed)
        rejected = runtime.confirm_pending_action(
            False,
            "voice",
            str(pending["pending_confirmation"]["id"]),
        )
        try:
            validate_public_url("http://127.0.0.1")
            unsafe_blocked = False
        except ValueError:
            unsafe_blocked = True

        required_keys = {"status", "message", "details", "source", "module", "capability_id", "suggested_next_step"}
        capability_ids = {item.capability_id for item in core.capabilities.list()}
        return [
            Check("central_core_entrypoint", callable(runtime.handle_user_input) and callable(core.handle_user_input), {"core": type(core).__name__}),
            Check("standard_result", required_keys <= greeting.keys(), greeting),
            Check(
                "capability_registry",
                {
                    "core.status",
                    "core.help",
                    "health.check",
                    "notes.create",
                    "memory.list",
                    "web.search",
                    "voice.status",
                    "model.status",
                    "model.warmup",
                    "model.start_ollama",
                    "gui.status",
                    "gui.active_request",
                    "gui.cancel_request",
                }
                <= capability_ids
                and {"memory.save", "memory.list"} <= runtime.tools.names(),
                {"count": len(capability_ids), "brokered_memory_tools": sorted({"memory.save", "memory.list"} & runtime.tools.names())},
            ),
            Check("registry_help", help_result["status"] == "OK" and help_result["capability_id"] == "core.help" and help_result["details"]["groups"]["OK"], help_result),
            Check("health_through_core", health["capability_id"] == "health.check" and "components" in health["details"], health),
            Check("daily_ux_handoff", prefixed_status["capability_id"] == "core.status" and "groups" in prefixed_status["details"], prefixed_status),
            Check("fast_greeting", greeting["module"] == "fast_router" and greeting["details"]["llm_called"] is False, greeting),
            Check("fast_stop", stop["capability_id"] == "core.stop" and stop["details"]["llm_called"] is False, stop),
            Check("honest_partial_and_missing", routines is not None and routines.status.value == "PARTIAL" and voice is not None and voice.status.value == "NOT_CONFIGURED", {"routine": routines.to_dict() if routines else None, "voice": voice.to_dict() if voice else None}),
            Check("web_search_phase0_safe", web["status"] == "NOT_CONFIGURED" and web["details"]["items"][0]["result"]["data"]["browser_opened"] is False, web),
            Check("confirmed_false_phase0_safe", rejected["status"] == "CANCELLED" and executions == [], rejected),
            Check("page_reader_phase0_safe", unsafe_blocked, {"url": "http://127.0.0.1"}),
        ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Check A.R.I.S. Core and Capability Registry.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    checks = run_aris_core_checks(Path(args.root).resolve())
    failures = [check for check in checks if not check.passed]
    payload = {
        "overall_status": "PASS" if not failures else "FAIL",
        "passed": len(checks) - len(failures),
        "total": len(checks),
        "checks": [check.to_dict() for check in checks],
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"A.R.I.S. Core Phase 1: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for check in checks:
            print(f"[{'PASS' if check.passed else 'FAIL'}] {check.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
