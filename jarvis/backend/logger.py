from __future__ import annotations

import json
import threading
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any


class JsonlLogger:
    def __init__(self, logs_dir: Path) -> None:
        self.logs_dir = logs_dir
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def _default(self, value: Any) -> Any:
        if isinstance(value, Enum):
            return value.value
        if is_dataclass(value):
            return asdict(value)
        if isinstance(value, Path):
            return str(value)
        return str(value)

    def log(self, stream: str, payload: dict[str, Any]) -> Path:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **payload,
        }
        path = self.logs_dir / f"{stream}.jsonl"
        line = json.dumps(entry, ensure_ascii=False, default=self._default)
        with self._lock:
            with path.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")
        return path

    def action(self, payload: dict[str, Any]) -> Path:
        return self.log("actions", payload)

    def error(self, payload: dict[str, Any]) -> Path:
        return self.log("errors", payload)

    def health(self, payload: dict[str, Any]) -> Path:
        return self.log("health", payload)

    def tool(self, payload: dict[str, Any]) -> Path:
        return self.log("tools", payload)

    def memory(self, payload: dict[str, Any]) -> Path:
        return self.log("memory", payload)

    def voice(self, payload: dict[str, Any]) -> Path:
        return self.log("voice", payload)
