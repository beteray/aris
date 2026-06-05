from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from jarvis.backend.status import FeatureStatus, HealthCheck
from jarvis.backend.tool_registry import ToolRegistry


@dataclass(frozen=True)
class PluginManifest:
    name: str
    version: str
    description: str
    enabled: bool
    tools: list[str] = field(default_factory=list)
    risk_levels: dict[str, str] = field(default_factory=dict)
    permissions: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PluginManifest":
        return cls(
            name=str(data["name"]),
            version=str(data.get("version", "0.0.0")),
            description=str(data.get("description", "")),
            enabled=bool(data.get("enabled", False)),
            tools=[str(item) for item in data.get("tools", [])],
            risk_levels={str(k): str(v) for k, v in data.get("risk_levels", {}).items()},
            permissions={str(k): str(v) for k, v in data.get("permissions", {}).items()},
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "enabled": self.enabled,
            "tools": self.tools,
            "risk_levels": self.risk_levels,
            "permissions": self.permissions,
        }


class PluginManager:
    def __init__(self, plugins_dir: Path, logger: Any | None = None) -> None:
        self.plugins_dir = plugins_dir
        self.logger = logger
        self._plugins: dict[str, PluginManifest] = {}

    def load(self) -> list[PluginManifest]:
        self._plugins.clear()
        if not self.plugins_dir.exists():
            return []
        for path in sorted(self.plugins_dir.glob("*/plugin.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                manifest = PluginManifest.from_dict(data)
                self._plugins[manifest.name] = manifest
            except Exception as exc:
                if self.logger is not None:
                    self.logger.error({"event": "plugin_load_error", "path": str(path), "error": str(exc)})
        return self.list_plugins()

    def list_plugins(self) -> list[PluginManifest]:
        return sorted(self._plugins.values(), key=lambda item: item.name)

    def health_checks(self, registry: ToolRegistry) -> list[HealthCheck]:
        checks: list[HealthCheck] = []
        tool_names = registry.names()
        for plugin in self.list_plugins():
            if not plugin.enabled:
                checks.append(
                    HealthCheck(
                        name=f"plugin:{plugin.name}",
                        status=FeatureStatus.DISABLED,
                        message="Plugin is disabled.",
                    )
                )
                continue
            missing_tools = [tool for tool in plugin.tools if tool not in tool_names]
            if missing_tools:
                checks.append(
                    HealthCheck(
                        name=f"plugin:{plugin.name}",
                        status=FeatureStatus.ERROR,
                        message="Plugin declares tools that are not registered.",
                        details={"missing_tools": missing_tools},
                    )
                )
                continue
            checks.append(
                HealthCheck(
                    name=f"plugin:{plugin.name}",
                    status=FeatureStatus.WORKING,
                    message="Plugin manifest loaded and declared tools are registered.",
                    details={"tools": plugin.tools},
                )
            )
        return checks
