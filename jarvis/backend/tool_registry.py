from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.config import JarvisConfig
from jarvis.backend.logger import JsonlLogger
from jarvis.backend.memory import MemoryStore
from jarvis.backend.permissions import PermissionMode, RiskLevel


@dataclass
class ToolContext:
    config: JarvisConfig
    logger: JsonlLogger
    connectors: Any
    memory: MemoryStore
    aliases: Any | None = None
    macros: Any | None = None
    undo_manager: Any | None = None
    connector_builder: Any | None = None
    file_manager: Any | None = None


ToolHandler = Callable[[dict[str, Any], ToolContext], ToolExecution]


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    risk: RiskLevel
    required_mode: PermissionMode
    handler: ToolHandler
    enabled: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "risk": self.risk.value,
            "required_mode": self.required_mode.value,
            "enabled": self.enabled,
        }


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        if spec.name in self._tools:
            raise ValueError(f"Tool already registered: {spec.name}")
        self._tools[spec.name] = spec

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def list_tools(self) -> list[ToolSpec]:
        return sorted(self._tools.values(), key=lambda item: item.name)

    def names(self) -> set[str]:
        return set(self._tools)

    def to_dict(self) -> list[dict[str, Any]]:
        return [tool.to_dict() for tool in self.list_tools()]
