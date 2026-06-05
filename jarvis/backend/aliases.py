from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jarvis.backend.logger import JsonlLogger
from jarvis.backend.status import FeatureStatus, HealthCheck


def _clean_phrase(value: str) -> str:
    return value.strip().strip("\"'`„”").strip(" .,:;")


@dataclass(frozen=True)
class AliasEntry:
    alias: str
    target: str

    def to_dict(self) -> dict[str, str]:
        return {"alias": self.alias, "target": self.target}


class AliasStore:
    def __init__(self, path: Path, logger: JsonlLogger | None = None) -> None:
        self.path = path
        self.logger = logger
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text("{}", encoding="utf-8")
        self._aliases: dict[str, str] = {}
        self.load()

    def load(self) -> None:
        data = json.loads(self.path.read_text(encoding="utf-8") or "{}")
        if not isinstance(data, dict):
            raise ValueError("aliases.json must contain a JSON object.")
        self._aliases = {_clean_phrase(str(key)).lower(): _clean_phrase(str(value)) for key, value in data.items()}

    def save(self) -> None:
        visible = {key: self._aliases[key] for key in sorted(self._aliases)}
        self.path.write_text(json.dumps(visible, indent=2, ensure_ascii=False), encoding="utf-8")

    def set_alias(self, alias: str, target: str) -> AliasEntry:
        clean_alias = _clean_phrase(alias).lower()
        clean_target = _clean_phrase(target)
        if not clean_alias:
            raise ValueError("Alias cannot be empty.")
        if not clean_target:
            raise ValueError("Alias target cannot be empty.")
        self._aliases[clean_alias] = clean_target
        self.save()
        if self.logger is not None:
            self.logger.memory({"event": "alias_set", "alias": clean_alias, "target": clean_target})
        return AliasEntry(alias=clean_alias, target=clean_target)

    def resolve(self, value: str) -> str:
        clean = _clean_phrase(value).lower()
        return self._aliases.get(clean, _clean_phrase(value))

    def list_aliases(self) -> list[AliasEntry]:
        return [AliasEntry(alias=alias, target=target) for alias, target in sorted(self._aliases.items())]

    def replace_known_aliases(self, text: str) -> str:
        result = text
        for alias, target in sorted(self._aliases.items(), key=lambda item: len(item[0]), reverse=True):
            result = re.sub(rf"\b{re.escape(alias)}\b", target, result, flags=re.IGNORECASE)
        return result

    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name="aliases",
            status=FeatureStatus.WORKING,
            message=f"{len(self._aliases)} aliases loaded.",
            details={"count": len(self._aliases)},
        )

    def to_dict(self) -> list[dict[str, Any]]:
        return [entry.to_dict() for entry in self.list_aliases()]
