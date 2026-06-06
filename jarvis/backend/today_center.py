from __future__ import annotations

import json
import platform
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psutil

from jarvis.backend.config import JarvisConfig
from jarvis.backend.connector_registry import ConnectorRegistry
from jarvis.backend.memory import MemoryStore
from jarvis.backend.status import FeatureStatus, HealthCheck


class TodayCenter:
    def __init__(
        self,
        config: JarvisConfig,
        memory: MemoryStore,
        connectors: ConnectorRegistry,
        android_bridge: Any | None = None,
    ) -> None:
        self.config = config
        self.memory = memory
        self.connectors = connectors
        self.android_bridge = android_bridge

    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name="today_center",
            status=FeatureStatus.WORKING,
            message="Today Center can assemble local status, notes, actions, connector, Android, and project data.",
        )

    def snapshot(self) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        return {
            "generated_at": now.isoformat(),
            "date": {
                "iso": now.date().isoformat(),
                "timezone": "UTC",
            },
            "system": self._system_status(),
            "android": self._android_status(),
            "recent_notes": [note.to_dict() for note in self.memory.list_notes(limit=5)],
            "recent_actions": self._recent_actions(limit=5),
            "connectors": self._connector_summary(),
            "current_project": self._project_info(),
            "quick_actions": self._quick_actions(),
        }

    def next_step(self) -> dict[str, Any]:
        snapshot = self.snapshot()
        suggestions = [
            {
                "label": "Review current project",
                "tool_name": "coding.project_info",
                "args": {},
                "risk": "READ_ONLY",
                "requires_confirmation": False,
            },
            {
                "label": "Check Android bridge",
                "tool_name": "android.status",
                "args": {},
                "risk": "READ_ONLY",
                "requires_confirmation": False,
            },
            {
                "label": "Preview focus plan",
                "tool_name": "mode.focus.plan",
                "args": {},
                "risk": "READ_ONLY",
                "requires_confirmation": False,
            },
        ]
        if not snapshot["recent_notes"]:
            suggestions.insert(
                0,
                {
                    "label": "Create a note",
                    "tool_name": "notes.create",
                    "args": {"title": "Today", "content": ""},
                    "risk": "LOW_RISK",
                    "requires_confirmation": False,
                },
            )
        return {
            "next_step": suggestions[0],
            "suggestions": suggestions,
            "executes_now": False,
            "hidden_automation": False,
        }

    def _system_status(self) -> dict[str, Any]:
        return {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "cpu_percent": psutil.cpu_percent(interval=0.0),
            "memory_percent": psutil.virtual_memory().percent,
        }

    def _android_status(self) -> dict[str, Any]:
        if self.android_bridge is None:
            return {"status": FeatureStatus.NOT_CONFIGURED.value, "message": "Android bridge is not available."}
        return self.android_bridge.status(self.connectors)

    def _connector_summary(self) -> list[dict[str, Any]]:
        summary: list[dict[str, Any]] = []
        for connector in self.connectors.list_connectors():
            check = connector.health_check()
            summary.append(
                {
                    "connector_id": connector.connector_id,
                    "display_name": connector.display_name,
                    "status": check.status.value,
                    "category": connector.metadata().get("category"),
                    "capabilities": connector.metadata().get("capabilities", []),
                    "limitations": connector.metadata().get("limitations", []),
                }
            )
        return summary

    def _project_info(self) -> dict[str, Any]:
        root = self.config.root_dir.resolve(strict=False)
        return {
            "root": str(root),
            "exists": root.exists(),
            "data_dir": str(self.config.data_dir),
            "logs_dir": str(self.config.logs_dir),
        }

    def _recent_actions(self, limit: int) -> list[dict[str, Any]]:
        path = self.config.logs_dir / "actions.jsonl"
        if not path.exists():
            return []
        entries: list[dict[str, Any]] = []
        for line in path.read_text(encoding="utf-8").splitlines()[-max(1, min(limit, 50)) :]:
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                entries.append({"raw": line})
        return entries

    def _quick_actions(self) -> list[dict[str, Any]]:
        return [
            {"label": "System status", "tool_name": "system.status", "risk": "READ_ONLY", "requires_confirmation": False},
            {"label": "Android status", "tool_name": "android.status", "risk": "READ_ONLY", "requires_confirmation": False},
            {"label": "Focus plan", "tool_name": "mode.focus.plan", "risk": "READ_ONLY", "requires_confirmation": False},
            {"label": "Backup project", "tool_name": "backup.create", "risk": "MEDIUM_RISK", "requires_confirmation": True},
        ]
