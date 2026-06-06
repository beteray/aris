from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class SmartHomeMemory:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, event: dict[str, Any], *, privacy_mode: bool) -> None:
        clean = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action": event.get("action"),
            "entity_id": None if privacy_mode else event.get("entity_id"),
            "room": None if privacy_mode else event.get("room"),
            "status": event.get("status"),
            "verified": bool(event.get("verified", False)),
        }
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(clean, ensure_ascii=True) + "\n")

    def recent(self, limit: int = 20) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        results: list[dict[str, Any]] = []
        for line in self.path.read_text(encoding="utf-8").splitlines()[-limit:]:
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(item, dict):
                results.append(item)
        return results
