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


ADVANCED_TOOLS = {
    "trust_rules.list", "trust_rules.set", "trust_rules.remove", "privacy_mode.set",
    "autopilot.status", "autopilot.set_enabled", "autopilot.execute", "action_firewall.evaluate",
    "goals.list", "goals.create", "goals.set_status", "task_planner.plan", "next_best_step.suggest",
    "quality_critic.review", "brain.dashboard", "setup.status", "setup.plan", "self_repair.plan",
}


@dataclass
class AdvancedCheck:
    name: str
    passed: bool
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": "PASS" if self.passed else "FAIL", "message": self.message, "details": self.details}


def _record(results: list[AdvancedCheck], name: str, passed: bool, message: str, **details: Any) -> None:
    results.append(AdvancedCheck(name, passed, message, details))


def run_advanced_checks(root: Path) -> list[AdvancedCheck]:
    results: list[AdvancedCheck] = []
    with tempfile.TemporaryDirectory(prefix="jarvis_advanced_") as tmp:
        temp_root = Path(tmp)
        runtime = create_runtime(temp_root)
        missing = sorted(ADVANCED_TOOLS - runtime.tools.names())
        health = {check.name: check.status.value for check in runtime.health_monitor.run_checks().checks}
        _record(
            results,
            "advanced_registry_health",
            not missing
            and health.get("action_firewall") == "WORKING"
            and health.get("autopilot") == "DISABLED"
            and health.get("goal_system") == "WORKING"
            and health.get("task_planner") == "WORKING"
            and health.get("quality_critic") == "WORKING"
            and health.get("next_best_step") == "WORKING",
            "Advanced pack tools and honest health states are registered.",
            missing=missing,
            health=health,
        )

        runtime.set_mode("ASSIST")
        set_never = runtime.broker.execute("trust_rules.set", args={"tool_name": "notes.create", "rule": "never_allow"})
        blocked_note = runtime.broker.execute("notes.create", args={"title": "Blocked", "content": "must not exist"})
        remove = runtime.broker.execute("trust_rules.remove", args={"tool_name": "notes.create"})
        created_note = runtime.broker.execute("notes.create", args={"title": "Allowed", "content": "real note"})
        reloaded = create_runtime(temp_root)
        rules_path = temp_root / "data" / "trust_rules.json"
        _record(
            results,
            "advanced_trust_firewall",
            set_never.status == ActionStatus.SUCCESS
            and blocked_note.status == ActionStatus.BLOCKED
            and remove.status == ActionStatus.SUCCESS
            and created_note.status == ActionStatus.SUCCESS
            and rules_path.exists()
            and reloaded.trust_rules.rule_for("notes.create") is None,
            "Trust Rules persist and Action Firewall really blocks a state-changing action.",
            set_never=set_never.to_dict(),
            blocked_note=blocked_note.to_dict(),
            created_note=created_note.to_dict(),
        )

        runtime = create_runtime(temp_root)
        runtime.set_mode("ASSIST")
        disabled = runtime.broker.execute("autopilot.execute", args={"tool_name": "system.status", "args": {}})
        enabled = runtime.broker.execute("autopilot.set_enabled", args={"enabled": True})
        auto_status = runtime.broker.execute("autopilot.execute", args={"tool_name": "system.status", "args": {}})
        auto_note = runtime.broker.execute(
            "autopilot.execute",
            args={"tool_name": "notes.create", "args": {"title": "Auto", "content": "created through brokered autopilot"}},
        )
        high = runtime.broker.execute(
            "autopilot.execute",
            args={"tool_name": "files.permanent_delete", "args": {"path": str(temp_root / "missing.txt")}},
        )
        _record(
            results,
            "advanced_autopilot",
            disabled.status == ActionStatus.BLOCKED
            and enabled.status == ActionStatus.SUCCESS
            and auto_status.status == ActionStatus.SUCCESS
            and auto_status.verification.get("used_action_broker") is True
            and auto_note.status == ActionStatus.SUCCESS
            and len(runtime.memory.list_notes()) >= 1
            and high.status == ActionStatus.BLOCKED,
            "Autopilot is disabled by default, uses Action Broker when enabled, performs safe work, and blocks critical work.",
            disabled=disabled.to_dict(),
            enabled=enabled.to_dict(),
            auto_status=auto_status.to_dict(),
            auto_note=auto_note.to_dict(),
            high=high.to_dict(),
        )

        screenshot_voice = runtime.broker.execute(
            "screen.screenshot_request",
            confirmed=True,
            confirmation_kind="voice",
        )
        runtime.set_mode("CONTROL")
        screenshot_popup = runtime.broker.execute(
            "screen.screenshot_request",
            confirmed=True,
            confirmation_kind="popup",
        )
        _record(
            results,
            "advanced_privacy_mode",
            screenshot_voice.status == ActionStatus.BLOCKED
            and screenshot_popup.status == ActionStatus.NOT_CONFIGURED
            and screenshot_popup.data.get("screenshot_captured") is False,
            "Privacy Mode rejects non-visible screenshot confirmation and no screenshot is faked.",
            voice=screenshot_voice.to_dict(),
            popup=screenshot_popup.to_dict(),
        )

        runtime.set_mode("ASSIST")
        goal = runtime.broker.execute("goals.create", args={"title": "Napraw projekt", "description": "Run safe checks"})
        goals = runtime.broker.execute("goals.list")
        plan = runtime.broker.execute("task_planner.plan", args={"objective": "debug projekt i testy"})
        next_step = runtime.broker.execute("next_best_step.suggest")
        critic = runtime.broker.execute("quality_critic.review")
        dashboard = runtime.broker.execute("brain.dashboard")
        _record(
            results,
            "advanced_brain_features",
            goal.status == ActionStatus.SUCCESS
            and goals.status == ActionStatus.SUCCESS
            and plan.status == ActionStatus.SUCCESS
            and plan.data["plan"]["executes_now"] is False
            and next_step.status == ActionStatus.SUCCESS
            and critic.status == ActionStatus.SUCCESS
            and dashboard.status == ActionStatus.SUCCESS
            and dashboard.data.get("hidden_automation") is False,
            "Goals, planner, Next Best Step, Quality Critic, and Brain Dashboard use real local state.",
            goal=goal.to_dict(),
            plan=plan.to_dict(),
            next_step=next_step.to_dict(),
            critic=critic.to_dict(),
            dashboard=dashboard.to_dict(),
        )
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Jarvis Advanced Improvement Pack acceptance checks.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    results = run_advanced_checks(Path(args.root).resolve())
    failed = [item for item in results if not item.passed]
    payload = {"overall_status": "PASS" if not failed else "FAIL", "passed": len(results) - len(failed), "total": len(results), "checks": [item.to_dict() for item in results]}
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"Jarvis advanced pack acceptance: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for item in results:
            print(f"[{'PASS' if item.passed else 'FAIL'}] {item.name}: {item.message}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
