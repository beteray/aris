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
    tool_registry: Any | None = None
    aliases: Any | None = None
    macros: Any | None = None
    undo_manager: Any | None = None
    connector_builder: Any | None = None
    app_discovery: Any | None = None
    app_learning: Any | None = None
    file_manager: Any | None = None
    android_bridge: Any | None = None
    mode_planner: Any | None = None
    routines: Any | None = None
    today_center: Any | None = None
    plugin_manager: Any | None = None
    voice_input: Any | None = None
    voice_output: Any | None = None
    trust_rules: Any | None = None
    action_firewall: Any | None = None
    autopilot: Any | None = None
    goals: Any | None = None
    task_planner: Any | None = None
    quality_critic: Any | None = None
    next_best_step: Any | None = None
    setup_assistant: Any | None = None
    smart_home: Any | None = None
    model_runtime: Any | None = None
    runtime_activity: Any | None = None
    broker: Any | None = None
    health_monitor: Any | None = None
    web_search: Any | None = None
    web_research: Any | None = None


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
