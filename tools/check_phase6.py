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

from jarvis.backend.action_types import ActionStatus
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.status import FeatureStatus
from tools.check_phase1 import run_phase1_checks
from tools.check_phase2 import run_phase2_checks
from tools.check_phase3 import run_phase3_checks
from tools.check_phase4 import run_phase4_checks
from tools.check_phase5 import run_phase5_checks


PHASE6_TOOLS = {
    "mode.gaming.plan",
    "mode.streaming.plan",
    "mode.focus.plan",
    "mode.school.plan",
    "routines.list",
    "routines.set_enabled",
    "routines.preview",
    "today.snapshot",
    "today.next_step",
}


@dataclass
class Phase6Check:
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


def _record(results: list[Phase6Check], name: str, passed: bool, message: str, **details: Any) -> None:
    results.append(Phase6Check(name=name, passed=passed, message=message, details=details))


def _new_runtime_root() -> tempfile.TemporaryDirectory[str]:
    return tempfile.TemporaryDirectory(prefix="jarvis_phase6_")


def _check_previous_phases(root: Path, results: list[Phase6Check], include_previous: bool) -> None:
    if not include_previous:
        _record(results, "phase6_previous_phase_regression", True, "Previous phase regression checks skipped by flag.")
        return
    failures = {
        "phase1": [item.to_dict() for item in run_phase1_checks(root, live_ai=False, gui=False) if not item.passed],
        "phase2": [item.to_dict() for item in run_phase2_checks(root) if not item.passed],
        "phase3": [item.to_dict() for item in run_phase3_checks(root, include_previous=False) if not item.passed],
        "phase4": [item.to_dict() for item in run_phase4_checks(root, include_previous=False) if not item.passed],
        "phase5": [item.to_dict() for item in run_phase5_checks(root, include_previous=False) if not item.passed],
    }
    _record(
        results,
        "phase6_previous_phase_regression",
        not any(failures.values()),
        "Phase 1 through Phase 5 still pass." if not any(failures.values()) else "Previous phase regression check failed.",
        failures=failures,
    )


def _check_registry_and_health(results: list[Phase6Check]) -> None:
    with _new_runtime_root() as tmp:
        root = Path(tmp)
        runtime = create_runtime(root)
        missing_tools = sorted(PHASE6_TOOLS - runtime.tools.names())
        checks = {check.name: check.to_dict() for check in runtime.health_monitor.run_checks().checks}
        routine_file = root / "data" / "routines.json"
        _record(
            results,
            "phase6_registry_and_health",
            not missing_tools
            and checks.get("mode_planner", {}).get("status") == FeatureStatus.PARTIAL.value
            and checks.get("routines", {}).get("status") == FeatureStatus.PARTIAL.value
            and checks.get("today_center", {}).get("status") == FeatureStatus.WORKING.value
            and routine_file.exists(),
            "Phase 6 tools are registered; plan-only modes and non-executing routines report PARTIAL.",
            missing_tools=missing_tools,
            health={name: checks.get(name) for name in ["mode_planner", "routines", "today_center"]},
            routine_file=str(routine_file),
        )


def _check_mode_plans(results: list[Phase6Check]) -> None:
    with _new_runtime_root() as tmp:
        runtime = create_runtime(Path(tmp))
        plans = {
            "gaming": runtime.broker.execute("mode.gaming.plan"),
            "streaming": runtime.broker.execute("mode.streaming.plan"),
            "focus": runtime.broker.execute("mode.focus.plan"),
            "school": runtime.broker.execute("mode.school.plan"),
        }
        streaming_steps = plans["streaming"].data.get("plan", {}).get("steps", [])
        risky_steps = [step for step in streaming_steps if step.get("risk") in {"HIGH_RISK", "CRITICAL_RISK"}]
        _record(
            results,
            "phase6_visible_mode_plans",
            all(result.status == ActionStatus.SUCCESS for result in plans.values())
            and all(result.data["plan"]["hidden_automation"] is False for result in plans.values())
            and all(result.data["plan"]["executes_now"] is False for result in plans.values())
            and risky_steps
            and risky_steps[0]["requires_confirmation"] is True
            and risky_steps[0]["capability_status"] == FeatureStatus.NOT_CONFIGURED.value,
            "Mode planners create visible brokered plans only; risky streaming steps are confirmation-requiring and not configured.",
            plans={name: result.to_dict() for name, result in plans.items()},
        )


def _check_routines(results: list[Phase6Check]) -> None:
    with _new_runtime_root() as tmp:
        root = Path(tmp)
        runtime = create_runtime(root)
        listed = runtime.broker.execute("routines.list")
        blocked = runtime.broker.execute("routines.set_enabled", args={"name": "morning_brief", "enabled": True})
        runtime.set_mode("ASSIST")
        enabled = runtime.broker.execute("routines.set_enabled", args={"name": "morning_brief", "enabled": True})
        preview = runtime.broker.execute("routines.preview", args={"name": "morning_brief"})
        reloaded = create_runtime(root)
        relisted = reloaded.broker.execute("routines.list")
        enabled_routines = [
            routine["name"]
            for routine in relisted.data.get("routines", [])
            if isinstance(routine, dict) and routine.get("enabled")
        ]
        _record(
            results,
            "phase6_routines_visible_persistent",
            listed.status == ActionStatus.SUCCESS
            and listed.data.get("hidden_automation") is False
            and blocked.status == ActionStatus.BLOCKED
            and enabled.status == ActionStatus.SUCCESS
            and preview.status == ActionStatus.SUCCESS
            and preview.data.get("will_execute") is False
            and "morning_brief" in enabled_routines,
            "Routines are visible, enablement is broker-gated, previews do not execute, and state persists.",
            listed=listed.to_dict(),
            blocked=blocked.to_dict(),
            enabled=enabled.to_dict(),
            preview=preview.to_dict(),
            relisted=relisted.to_dict(),
        )


def _check_today_center_and_ncu(results: list[Phase6Check]) -> None:
    with _new_runtime_root() as tmp:
        runtime = create_runtime(Path(tmp))
        runtime.set_mode("ASSIST")
        runtime.broker.execute("notes.create", args={"title": "Today", "content": "real note for Today Center"})
        snapshot = runtime.broker.execute("today.snapshot")
        next_step = runtime.broker.execute("today.next_step")
        gaming = runtime.ncu.parse("tryb grania")
        streaming = runtime.ncu.parse("tryb streamingu")
        focus = runtime.ncu.parse("tryb skupienia")
        school = runtime.ncu.parse("tryb szkoly")
        data = snapshot.data.get("snapshot", {})
        required_snapshot_keys = {
            "generated_at",
            "date",
            "system",
            "android",
            "recent_notes",
            "recent_actions",
            "connectors",
            "current_project",
            "quick_actions",
        }
        _record(
            results,
            "phase6_today_center_and_ncu",
            snapshot.status == ActionStatus.SUCCESS
            and required_snapshot_keys.issubset(data.keys())
            and data["recent_notes"]
            and any(item.get("connector_id") == "android" for item in data["connectors"])
            and next_step.status == ActionStatus.SUCCESS
            and next_step.data.get("executes_now") is False
            and [gaming.actions[0].tool_name, streaming.actions[0].tool_name, focus.actions[0].tool_name, school.actions[0].tool_name]
            == ["mode.gaming.plan", "mode.streaming.plan", "mode.focus.plan", "mode.school.plan"],
            "Today Center exposes real local data and NCU routes Phase 6 mode commands to plan tools.",
            snapshot=snapshot.to_dict(),
            next_step=next_step.to_dict(),
            ncu={
                "gaming": gaming.to_dict(),
                "streaming": streaming.to_dict(),
                "focus": focus.to_dict(),
                "school": school.to_dict(),
            },
        )


def run_phase6_checks(root: Path, include_previous: bool = True) -> list[Phase6Check]:
    results: list[Phase6Check] = []
    _check_previous_phases(root, results, include_previous=include_previous)
    _check_registry_and_health(results)
    _check_mode_plans(results)
    _check_routines(results)
    _check_today_center_and_ncu(results)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Jarvis Phase 6 modes/routines/today acceptance checks.")
    parser.add_argument("--root", default=".", help="Project root. Defaults to current directory.")
    parser.add_argument("--json", action="store_true", help="Print JSON instead of a text table.")
    parser.add_argument("--skip-previous", action="store_true", help="Skip Phase 1/2/3/4/5 regression checks.")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    results = run_phase6_checks(root, include_previous=not args.skip_previous)
    failed = [item for item in results if not item.passed]
    payload = {
        "phase": "Phase 6",
        "overall_status": "PASS" if not failed else "FAIL",
        "passed": len(results) - len(failed),
        "total": len(results),
        "checks": [item.to_dict() for item in results],
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"Jarvis Phase 6 acceptance: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for item in results:
            marker = "PASS" if item.passed else "FAIL"
            print(f"[{marker}] {item.name}: {item.message}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
