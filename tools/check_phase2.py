from __future__ import annotations

import argparse
import json
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from jarvis.backend.action_types import ActionStatus, ToolExecution
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.permissions import PermissionMode, RiskLevel
from jarvis.backend.status import FeatureStatus
from jarvis.backend.tool_registry import ToolSpec
from tools.check_phase1 import run_phase1_checks


PHASE2_TOOLS = {
    "aliases.set",
    "aliases.list",
    "macros.set",
    "macros.list",
    "undo.last",
    "memory.correction",
}

PHASE2_HEALTH_CHECKS = {
    "ncu",
    "context_stack",
    "action_queue",
    "simulation_engine",
    "undo_manager",
    "aliases",
    "macros",
    "confirmation_popups",
}


@dataclass
class Phase2Check:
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


def _record(results: list[Phase2Check], name: str, passed: bool, message: str, **details: Any) -> None:
    results.append(Phase2Check(name=name, passed=passed, message=message, details=details))


def _new_runtime_root() -> tempfile.TemporaryDirectory[str]:
    return tempfile.TemporaryDirectory(prefix="jarvis_phase2_")


def _check_phase1_regression(root: Path, results: list[Phase2Check], include_phase1: bool) -> None:
    if not include_phase1:
        _record(results, "phase2_phase1_regression", True, "Phase 1 regression check skipped by flag.")
        return
    phase1_results = run_phase1_checks(root, live_ai=False, gui=False)
    failures = [item.to_dict() for item in phase1_results if not item.passed]
    _record(
        results,
        "phase2_phase1_regression",
        not failures,
        "Phase 1 still passes." if not failures else "Phase 1 regression check failed.",
        failures=failures,
    )


def _check_registry_and_health(results: list[Phase2Check]) -> None:
    with _new_runtime_root() as tmp:
        runtime = create_runtime(Path(tmp))
        registered = runtime.tools.names()
        missing_tools = sorted(PHASE2_TOOLS - registered)
        _record(
            results,
            "phase2_tool_registry",
            not missing_tools,
            "Phase 2 tools are registered." if not missing_tools else "Some Phase 2 tools are missing.",
            missing=missing_tools,
        )

        checks = {check.name: check for check in runtime.health_monitor.run_checks().checks}
        failing = [
            name
            for name in sorted(PHASE2_HEALTH_CHECKS)
            if name not in checks or checks[name].status != FeatureStatus.WORKING
        ]
        _record(
            results,
            "phase2_health_statuses",
            not failing,
            "Phase 2 health checks are WORKING."
            if not failing
            else "Some Phase 2 health checks are not WORKING.",
            failing=failing,
            statuses={name: checks[name].status.value for name in sorted(PHASE2_HEALTH_CHECKS) if name in checks},
        )


def _check_ncu(results: list[Phase2Check]) -> None:
    with _new_runtime_root() as tmp:
        runtime = create_runtime(Path(tmp))
        parsed = runtime.ncu.parse("zapisz notatke: phase two i sprawdz pc")
        tool_names = [action.tool_name for action in parsed.actions]
        _record(
            results,
            "phase2_ncu_multi_action",
            parsed.goal == "multi_action"
            and tool_names == ["notes.create", "system.status"]
            and all(action.implemented for action in parsed.actions),
            "NCU parses a safe Phase 2 multi-action command.",
            parsed=parsed.to_dict(),
        )

        runtime.aliases.set_alias("np", "notepad")
        alias = runtime.ncu.parse("odpal np")
        alias_action = alias.actions[0] if alias.actions else None
        _record(
            results,
            "phase2_alias_resolution",
            alias_action is not None
            and alias_action.target == "notepad"
            and alias_action.tool_name == "app.launch",
            "Aliases resolve before action planning.",
            parsed=alias.to_dict(),
        )

        runtime.macros.set_macro("quick check", "status, pokaz notatki")
        macro = runtime.ncu.parse("quick check")
        _record(
            results,
            "phase2_macro_expansion",
            macro.macro_expanded_from == "quick check"
            and [action.tool_name for action in macro.actions] == ["system.status", "notes.list"],
            "Macros expand into multiple parsed actions.",
            parsed=macro.to_dict(),
        )


def _check_context(results: list[Phase2Check]) -> None:
    with _new_runtime_root() as tmp:
        runtime = create_runtime(Path(tmp))
        runtime.context_stack.set("last_assistant_answer", "Single context value", source="phase2_check")
        single = runtime.ncu.parse("zapisz to")
        single_action = single.actions[0] if single.actions else None
        _record(
            results,
            "phase2_context_single_reference",
            not single.clarification_needed
            and single_action is not None
            and single_action.tool_name == "notes.create"
            and single_action.args.get("content") == "Single context value",
            "Single context references resolve without clarification.",
            parsed=single.to_dict(),
        )

    with _new_runtime_root() as tmp:
        runtime = create_runtime(Path(tmp))
        runtime.context_stack.set("last_assistant_answer", "Answer", source="phase2_check")
        runtime.context_stack.set("clipboard", "Clipboard", source="phase2_check")
        ambiguous = runtime.ncu.parse("zapisz to")
        _record(
            results,
            "phase2_context_clarification",
            ambiguous.clarification_needed
            and ambiguous.clarification_type == "context_choice"
            and [choice["id"] for choice in ambiguous.clarification_choices] == ["last_answer", "clipboard"],
            "Ambiguous context references ask for a concrete choice.",
            parsed=ambiguous.to_dict(),
        )


def _check_queue_simulation_and_not_configured(results: list[Phase2Check]) -> None:
    with _new_runtime_root() as tmp:
        runtime = create_runtime(Path(tmp))
        runtime.set_mode("ASSIST")
        executed = runtime.handle_natural_command("zapisz notatke: kolejka i sprawdz pc")
        _record(
            results,
            "phase2_action_queue_execution",
            executed["status"] == "SUCCESS"
            and runtime.memory.list_notes()[0].content == "kolejka"
            and [item["status"] for item in executed["items"]] == ["COMPLETED", "COMPLETED"],
            "Action Queue executes safe parsed actions through the broker.",
            result=executed,
        )

        unsupported = runtime.handle_natural_command("wylacz Fortnite")
        _record(
            results,
            "phase2_not_configured_honesty",
            unsupported["status"] == "PARTIAL"
            and unsupported["items"][0]["status"] == "NOT_CONFIGURED"
            and unsupported["items"][0]["result"]["status"] == ActionStatus.NOT_CONFIGURED.value,
            "Unsupported actions are reported as NOT_CONFIGURED, not fake success.",
            result=unsupported,
        )

    with _new_runtime_root() as tmp:
        runtime = create_runtime(Path(tmp))
        runtime.set_mode("ASSIST")
        simulated = runtime.handle_natural_command("zapisz notatke: symulacja", simulate=True)
        _record(
            results,
            "phase2_simulation_mode",
            simulated["status"] == "SIMULATED"
            and runtime.memory.list_notes() == []
            and simulated["items"][0]["result"]["verification"]["handler_executed"] is False,
            "Simulation validates actions without executing handlers.",
            result=simulated,
        )


def _check_confirmation(results: list[Phase2Check]) -> None:
    with _new_runtime_root() as tmp:
        runtime = create_runtime(Path(tmp))
        runtime.tools.register(
            ToolSpec(
                name="phase2.test.medium",
                description="In-memory Phase 2 confirmation test tool.",
                risk=RiskLevel.MEDIUM_RISK,
                required_mode=PermissionMode.CONTROL,
                handler=lambda _args, _context: ToolExecution.success("medium action ran"),
            )
        )
        runtime.set_mode("CONTROL")
        needs_confirmation = runtime.broker.execute("phase2.test.medium")
        confirmed = runtime.broker.execute(
            "phase2.test.medium",
            confirmed=True,
            confirmation_kind="voice",
        )
        _record(
            results,
            "phase2_confirmation_flow",
            needs_confirmation.status == ActionStatus.NEEDS_CONFIRMATION
            and needs_confirmation.required_confirmation == "voice"
            and confirmed.status == ActionStatus.SUCCESS,
            "Medium-risk actions require and accept the correct confirmation.",
            needs_confirmation=needs_confirmation.to_dict(),
            confirmed=confirmed.to_dict(),
        )


def _check_undo_corrections_and_logs(results: list[Phase2Check]) -> None:
    with _new_runtime_root() as tmp:
        root = Path(tmp)
        runtime = create_runtime(root)
        runtime.set_mode("ASSIST")

        created = runtime.broker.execute(
            "notes.create",
            args={"title": "Undo me", "content": "temporary phase2 note"},
        )
        undone = runtime.broker.execute("undo.last", args={})
        _record(
            results,
            "phase2_undo_note",
            created.status == ActionStatus.SUCCESS
            and undone.status == ActionStatus.SUCCESS
            and runtime.memory.list_notes() == [],
            "Undo reverses note creation.",
            created=created.to_dict(),
            undone=undone.to_dict(),
        )

        runtime.context_stack.set("last_user_command", "odpal Disc", source="phase2_check")
        correction = runtime.handle_natural_command("Nie, chodzilo mi o Discorda")
        memories = runtime.memory.list_memories(memory_type="correction_memory")
        _record(
            results,
            "phase2_correction_memory",
            correction["status"] == "SUCCESS"
            and len(memories) == 1
            and "Discord" in memories[0].content,
            "Corrections create real local correction memory entries.",
            result=correction,
            memories=[memory.to_dict() for memory in memories],
        )

        alias = runtime.broker.execute("aliases.set", args={"alias": "phase2", "target": "Phase Two"})
        aliases = runtime.broker.execute("aliases.list")
        macro = runtime.broker.execute("macros.set", args={"name": "phase2 check", "expansion": "status"})
        macros = runtime.broker.execute("macros.list")
        actions_log = root / "logs" / "actions.jsonl"
        memory_log = root / "logs" / "memory.jsonl"
        action_text = actions_log.read_text(encoding="utf-8") if actions_log.exists() else ""
        memory_text = memory_log.read_text(encoding="utf-8") if memory_log.exists() else ""
        _record(
            results,
            "phase2_alias_macro_tools_and_logs",
            alias.status == ActionStatus.SUCCESS
            and aliases.status == ActionStatus.SUCCESS
            and macro.status == ActionStatus.SUCCESS
            and macros.status == ActionStatus.SUCCESS
            and "action_result" in action_text
            and ("alias_set" in memory_text or "macro_set" in memory_text),
            "Alias/macro tools work and JSONL logs are written.",
            alias=alias.to_dict(),
            aliases=aliases.to_dict(),
            macro=macro.to_dict(),
            macros=macros.to_dict(),
            actions_log=str(actions_log),
            memory_log=str(memory_log),
        )


def run_phase2_checks(root: Path, include_phase1: bool = True) -> list[Phase2Check]:
    results: list[Phase2Check] = []
    _check_phase1_regression(root, results, include_phase1=include_phase1)
    _check_registry_and_health(results)
    _check_ncu(results)
    _check_context(results)
    _check_queue_simulation_and_not_configured(results)
    _check_confirmation(results)
    _check_undo_corrections_and_logs(results)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Jarvis Phase 2 acceptance checks.")
    parser.add_argument("--root", default=".", help="Project root. Defaults to current directory.")
    parser.add_argument("--json", action="store_true", help="Print JSON instead of a text table.")
    parser.add_argument("--skip-phase1", action="store_true", help="Skip the embedded Phase 1 regression check.")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    results = run_phase2_checks(root, include_phase1=not args.skip_phase1)
    failed = [item for item in results if not item.passed]
    payload = {
        "phase": "Phase 2",
        "overall_status": "PASS" if not failed else "FAIL",
        "passed": len(results) - len(failed),
        "total": len(results),
        "checks": [item.to_dict() for item in results],
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"Jarvis Phase 2 acceptance: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for item in results:
            marker = "PASS" if item.passed else "FAIL"
            print(f"[{marker}] {item.name}: {item.message}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
