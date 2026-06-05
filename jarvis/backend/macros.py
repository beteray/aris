from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jarvis.backend.logger import JsonlLogger
from jarvis.backend.status import FeatureStatus, HealthCheck


def _clean_phrase(value: str) -> str:
    return value.strip().strip("\"'`„”").strip(" .,:;")


@dataclass(frozen=True)
class MacroEntry:
    name: str
    expansion: str

    def to_dict(self) -> dict[str, str]:
        return {"name": self.name, "expansion": self.expansion}


class MacroStore:
    def __init__(self, path: Path, logger: JsonlLogger | None = None) -> None:
        self.path = path
        self.logger = logger
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text("{}", encoding="utf-8")
        self._macros: dict[str, str] = {}
        self.load()

    def load(self) -> None:
        data = json.loads(self.path.read_text(encoding="utf-8") or "{}")
        if not isinstance(data, dict):
            raise ValueError("macros.json must contain a JSON object.")
        self._macros = {_clean_phrase(str(key)).lower(): _clean_phrase(str(value)) for key, value in data.items()}

    def save(self) -> None:
        visible = {key: self._macros[key] for key in sorted(self._macros)}
        self.path.write_text(json.dumps(visible, indent=2, ensure_ascii=False), encoding="utf-8")

    def set_macro(self, name: str, expansion: str) -> MacroEntry:
        clean_name = _clean_phrase(name).lower()
        clean_expansion = _clean_phrase(expansion)
        if not clean_name:
            raise ValueError("Macro name cannot be empty.")
        if not clean_expansion:
            raise ValueError("Macro expansion cannot be empty.")
        self._macros[clean_name] = clean_expansion
        self.save()
        if self.logger is not None:
            self.logger.memory({"event": "macro_set", "name": clean_name, "expansion": clean_expansion})
        return MacroEntry(name=clean_name, expansion=clean_expansion)

    def resolve(self, text: str) -> MacroEntry | None:
        clean = _clean_phrase(text).lower()
        if clean in self._macros:
            return MacroEntry(name=clean, expansion=self._macros[clean])
        without_wake = clean.removeprefix("jarvis ").strip()
        if without_wake in self._macros:
            return MacroEntry(name=without_wake, expansion=self._macros[without_wake])
        return None

    def list_macros(self) -> list[MacroEntry]:
        return [MacroEntry(name=name, expansion=expansion) for name, expansion in sorted(self._macros.items())]

    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name="macros",
            status=FeatureStatus.WORKING,
            message=f"{len(self._macros)} macros loaded.",
            details={"count": len(self._macros)},
        )

    def to_dict(self) -> list[dict[str, Any]]:
        return [entry.to_dict() for entry in self.list_macros()]
