from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jarvis.backend.logger import JsonlLogger
from jarvis.backend.status import FeatureStatus, HealthCheck


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class Routine:
    name: str
    enabled: bool = False
    description: str = ""
    steps: list[dict[str, Any]] = field(default_factory=list)
    updated_at: str = field(default_factory=_now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "enabled": self.enabled,
            "description": self.description,
            "steps": self.steps,
            "updated_at": self.updated_at,
            "hidden": False,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Routine":
        steps = data.get("steps", [])
        return cls(
            name=str(data.get("name", "")).strip(),
            enabled=bool(data.get("enabled", False)),
            description=str(data.get("description", "")),
            steps=steps if isinstance(steps, list) else [],
            updated_at=str(data.get("updated_at") or _now()),
        )


DEFAULT_ROUTINES: dict[str, Routine] = {
    "morning_brief": Routine(
        name="morning_brief",
        enabled=False,
        description="Prepare a visible morning summary.",
        steps=[
            {"tool_name": "today.snapshot", "args": {}, "risk": "READ_ONLY", "requires_confirmation": False},
            {"tool_name": "today.next_step", "args": {}, "risk": "READ_ONLY", "requires_confirmation": False},
        ],
    ),
    "focus_check": Routine(
        name="focus_check",
        enabled=False,
        description="Preview focus mode steps without changing apps or settings.",
        steps=[
            {"tool_name": "mode.focus.plan", "args": {}, "risk": "READ_ONLY", "requires_confirmation": False},
        ],
    ),
}


class RoutineStore:
    def __init__(self, path: Path, logger: JsonlLogger | None = None) -> None:
        self.path = path
        self.logger = logger
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._save(DEFAULT_ROUTINES)

    def list_routines(self) -> list[Routine]:
        return list(self._load().values())

    def set_enabled(self, name: str, enabled: bool) -> Routine:
        clean = name.strip()
        if not clean:
            raise ValueError("Routine name cannot be empty.")
        routines = self._load()
        routine = routines.get(clean)
        if routine is None:
            routine = Routine(name=clean, enabled=enabled, description="User-created visible routine.")
        else:
            routine = Routine(
                name=routine.name,
                enabled=enabled,
                description=routine.description,
                steps=routine.steps,
                updated_at=_now(),
            )
        routines[clean] = routine
        self._save(routines)
        if self.logger is not None:
            self.logger.memory({"event": "routine_enabled_set", "name": clean, "enabled": enabled})
        return routine

    def preview(self, name: str) -> dict[str, Any]:
        clean = name.strip()
        routines = self._load()
        routine = routines.get(clean)
        if routine is None:
            raise ValueError(f"Routine is not configured: {clean}")
        return {
            "routine": routine.to_dict(),
            "will_execute": False,
            "visible_only": True,
            "message": "Routine preview only; no hidden automation is executed.",
        }

    def health_check(self) -> HealthCheck:
        routines = self.list_routines()
        enabled = [routine.name for routine in routines if routine.enabled]
        return HealthCheck(
            name="routines",
            status=FeatureStatus.PARTIAL,
            message=f"{len(routines)} visible routine(s) configured; execution scheduler is not implemented.",
            details={"path": str(self.path), "enabled": enabled, "execution_available": False},
        )

    def _load(self) -> dict[str, Routine]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8") or "{}")
        except json.JSONDecodeError:
            data = {}
        if not isinstance(data, dict):
            data = {}
        routines = {
            name: Routine.from_dict({"name": name, **value})
            for name, value in data.items()
            if isinstance(value, dict)
        }
        if not routines:
            routines = dict(DEFAULT_ROUTINES)
            self._save(routines)
        return routines

    def _save(self, routines: dict[str, Routine]) -> None:
        payload = {name: routine.to_dict() for name, routine in sorted(routines.items())}
        self.path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
