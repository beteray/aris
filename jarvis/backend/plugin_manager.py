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
    def __init__(self, plugins_dir: Path, state_path: Path | None = None, logger: Any | None = None) -> None:
        self.plugins_dir = plugins_dir
        self.state_path = state_path
        self.logger = logger
        self._plugins: dict[str, PluginManifest] = {}
        if self.state_path is not None:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            if not self.state_path.exists():
                self.state_path.write_text("{}", encoding="utf-8")

    def load(self) -> list[PluginManifest]:
        self._plugins.clear()
        state = self._load_state()
        if not self.plugins_dir.exists():
            return []
        for path in sorted(self.plugins_dir.glob("*/plugin.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                manifest = PluginManifest.from_dict(data)
                override = state.get(manifest.name, {})
                if isinstance(override, dict) and "enabled" in override:
                    manifest = PluginManifest(
                        name=manifest.name,
                        version=manifest.version,
                        description=manifest.description,
                        enabled=bool(override["enabled"]),
                        tools=manifest.tools,
                        risk_levels=manifest.risk_levels,
                        permissions=manifest.permissions,
                    )
                self._plugins[manifest.name] = manifest
            except Exception as exc:
                if self.logger is not None:
                    self.logger.error({"event": "plugin_load_error", "path": str(path), "error": str(exc)})
        return self.list_plugins()

    def list_plugins(self) -> list[PluginManifest]:
        return sorted(self._plugins.values(), key=lambda item: item.name)

    def set_enabled(self, name: str, enabled: bool) -> PluginManifest:
        clean = name.strip()
        if not clean:
            raise ValueError("Plugin name cannot be empty.")
        if clean not in self._plugins:
            raise ValueError(f"Plugin is not loaded: {clean}")
        current = self._plugins[clean]
        updated = PluginManifest(
            name=current.name,
            version=current.version,
            description=current.description,
            enabled=enabled,
            tools=current.tools,
            risk_levels=current.risk_levels,
            permissions=current.permissions,
        )
        self._plugins[clean] = updated
        state = self._load_state()
        state[clean] = {"enabled": enabled}
        self._save_state(state)
        if self.logger is not None:
            self.logger.memory({"event": "plugin_enabled_set", "name": clean, "enabled": enabled})
        return updated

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
                        details={"tools": plugin.tools},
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
                    status=FeatureStatus.PARTIAL,
                    message="Plugin manifest loaded and declared tools are registered; executable plugin code is not loaded.",
                    details={"tools": plugin.tools, "code_loaded": False},
                )
            )
        return checks

    def _load_state(self) -> dict[str, Any]:
        if self.state_path is None or not self.state_path.exists():
            return {}
        try:
            data = json.loads(self.state_path.read_text(encoding="utf-8") or "{}")
        except json.JSONDecodeError:
            return {}
        return data if isinstance(data, dict) else {}

    def _save_state(self, state: dict[str, Any]) -> None:
        if self.state_path is None:
            return
        self.state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
