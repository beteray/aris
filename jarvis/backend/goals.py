from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jarvis.backend.logger import JsonlLogger
from jarvis.backend.status import FeatureStatus, HealthCheck


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class GoalStore:
    def __init__(self, path: Path, logger: JsonlLogger | None = None) -> None:
        self.path = path
        self.logger = logger
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text("[]", encoding="utf-8")

    def list_goals(self, status: str | None = None) -> list[dict[str, Any]]:
        goals = self._load()
        if status:
            goals = [goal for goal in goals if goal.get("status") == status.upper()]
        return goals

    def create(self, title: str, description: str = "") -> dict[str, Any]:
        clean = title.strip()
        if not clean:
            raise ValueError("Goal title cannot be empty.")
        goals = self._load()
        goal = {
            "id": str(uuid.uuid4()),
            "title": clean,
            "description": description.strip(),
            "status": "ACTIVE",
            "created_at": _now(),
            "updated_at": _now(),
        }
        goals.append(goal)
        self._save(goals)
        self._log("goal_created", {"goal_id": goal["id"], "title": clean})
        return goal

    def set_status(self, goal_id: str, status: str) -> dict[str, Any]:
        clean_status = status.strip().upper()
        if clean_status not in {"ACTIVE", "COMPLETED", "CANCELLED"}:
            raise ValueError(f"Unsupported goal status: {status}")
        goals = self._load()
        for goal in goals:
            if goal.get("id") == goal_id:
                goal["status"] = clean_status
                goal["updated_at"] = _now()
                self._save(goals)
                self._log("goal_status_set", {"goal_id": goal_id, "status": clean_status})
                return goal
        raise ValueError(f"Goal not found: {goal_id}")

    def health_check(self) -> HealthCheck:
        goals = self._load()
        active = sum(1 for goal in goals if goal.get("status") == "ACTIVE")
        return HealthCheck(
            name="goal_system",
            status=FeatureStatus.WORKING,
            message=f"{active} active goal(s), {len(goals)} total.",
            details={"path": str(self.path), "active": active, "total": len(goals)},
        )

    def _load(self) -> list[dict[str, Any]]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8") or "[]")
        except json.JSONDecodeError:
            data = []
        return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []

    def _save(self, goals: list[dict[str, Any]]) -> None:
        self.path.write_text(json.dumps(goals, indent=2, ensure_ascii=False), encoding="utf-8")

    def _log(self, event: str, payload: dict[str, Any]) -> None:
        if self.logger is not None:
            self.logger.memory({"event": event, **payload})
