from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from jarvis.backend.goals import GoalStore
from jarvis.backend.status import FeatureStatus, HealthCheck


class TaskPlanner:
    def plan(self, objective: str) -> dict[str, Any]:
        clean = objective.strip()
        if not clean:
            raise ValueError("Planner objective cannot be empty.")
        normalized = clean.lower()
        steps: list[dict[str, Any]] = [
            self._step("system.status", {}, "READ_ONLY", "Check current local health before acting."),
        ]
        if any(word in normalized for word in ["telefon", "android", "phone"]):
            steps.append(self._step("android.status", {}, "READ_ONLY", "Check configured phone delivery providers."))
        if any(word in normalized for word in ["projekt", "code", "kod", "test", "debug"]):
            steps.append(self._step("coding.project_info", {}, "READ_ONLY", "Inspect current project metadata."))
            steps.append(self._step("coding.check_requirements", {}, "READ_ONLY", "Check dependency consistency."))
        if any(word in normalized for word in ["research", "internet", "szukaj", "sprawdz"]):
            steps.append(
                self._step(
                    "browser.search",
                    {"query": clean},
                    "READ_ONLY",
                    "Search requires configured SearXNG and will report NOT_CONFIGURED otherwise.",
                )
            )
        steps.append(self._step("today.next_step", {}, "READ_ONLY", "Choose a visible next brokered step."))
        return {
            "objective": clean,
            "steps": steps,
            "executes_now": False,
            "hidden_automation": False,
            "message": "Plan prepared only; every execution must go through the Action Broker.",
        }

    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name="task_planner",
            status=FeatureStatus.WORKING,
            message="Task Planner creates visible brokered plans without hidden execution.",
        )

    def _step(self, tool_name: str, args: dict[str, Any], risk: str, reason: str) -> dict[str, Any]:
        return {
            "tool_name": tool_name,
            "args": args,
            "risk": risk,
            "reason": reason,
            "executes_now": False,
        }


class QualityCritic:
    def __init__(self, logs_dir: Path) -> None:
        self.logs_dir = logs_dir

    def review(self, limit: int = 100) -> dict[str, Any]:
        path = self.logs_dir / "actions.jsonl"
        if not path.exists():
            return {
                "status": FeatureStatus.PARTIAL.value,
                "reviewed": 0,
                "issues": ["No action log exists yet."],
                "counts": {},
            }
        entries: list[dict[str, Any]] = []
        for line in path.read_text(encoding="utf-8").splitlines()[-max(1, min(limit, 1000)) :]:
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            if item.get("event") == "action_result":
                entries.append(item)
        counts = Counter(str(item.get("execution_result", "UNKNOWN")) for item in entries)
        issues: list[str] = []
        if counts.get("ERROR", 0):
            issues.append(f"{counts['ERROR']} recent action error(s) need review.")
        if counts.get("NOT_CONFIGURED", 0):
            issues.append(f"{counts['NOT_CONFIGURED']} action(s) need setup/configuration.")
        if not entries:
            issues.append("No action_result records were available.")
        return {
            "status": FeatureStatus.WORKING.value,
            "reviewed": len(entries),
            "counts": dict(sorted(counts.items())),
            "issues": issues,
            "source": str(path),
            "does_not_modify_system": True,
        }

    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name="quality_critic",
            status=FeatureStatus.WORKING,
            message="Quality Critic reviews real JSONL action outcomes without modifying the system.",
            details={"logs_dir": str(self.logs_dir)},
        )


class NextBestStepEngine:
    def __init__(self, goals: GoalStore) -> None:
        self.goals = goals

    def suggest(self) -> dict[str, Any]:
        active = self.goals.list_goals(status="ACTIVE")
        if active:
            goal = active[0]
            return {
                "reason": "Active goal available.",
                "goal": goal,
                "step": {
                    "tool_name": "task_planner.plan",
                    "args": {"objective": goal["title"]},
                    "risk": "READ_ONLY",
                    "executes_now": False,
                },
            }
        return {
            "reason": "No active goal. Review local status first.",
            "goal": None,
            "step": {
                "tool_name": "today.snapshot",
                "args": {},
                "risk": "READ_ONLY",
                "executes_now": False,
            },
        }

    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name="next_best_step",
            status=FeatureStatus.WORKING,
            message="Next Best Step uses visible local goals and does not auto-execute.",
        )
