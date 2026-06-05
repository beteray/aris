from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psutil

from jarvis.backend.logger import JsonlLogger
from jarvis.backend.status import FeatureStatus, HealthCheck
from jarvis.connectors.app_connector_base import AppConnectorDefinition


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def slugify(value: str) -> str:
    lowered = value.strip().lower()
    slug = re.sub(r"[^a-z0-9_]+", "_", lowered)
    slug = re.sub(r"_+", "_", slug).strip("_")
    if not slug:
        raise ValueError("Connector name cannot be empty.")
    return slug[:64]


@dataclass(frozen=True)
class CustomConnectorManifest:
    connector_id: str
    display_name: str
    executable: str = ""
    process_names: list[str] = field(default_factory=list)
    fallback_commands: list[str] = field(default_factory=list)
    experimental: bool = True
    capabilities: list[str] = field(default_factory=lambda: ["status", "launch"])
    custom_actions: dict[str, str] = field(default_factory=dict)
    created_at: str = field(default_factory=_now)
    updated_at: str = field(default_factory=_now)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CustomConnectorManifest":
        return cls(
            connector_id=str(data["connector_id"]),
            display_name=str(data.get("display_name", data["connector_id"])),
            executable=str(data.get("executable", "")),
            process_names=[str(item) for item in data.get("process_names", [])],
            fallback_commands=[str(item) for item in data.get("fallback_commands", [])],
            experimental=bool(data.get("experimental", True)),
            capabilities=[str(item) for item in data.get("capabilities", ["status", "launch"])],
            custom_actions={str(key): str(value) for key, value in data.get("custom_actions", {}).items()},
            created_at=str(data.get("created_at", _now())),
            updated_at=str(data.get("updated_at", _now())),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "connector_id": self.connector_id,
            "display_name": self.display_name,
            "executable": self.executable,
            "process_names": self.process_names,
            "fallback_commands": self.fallback_commands,
            "experimental": self.experimental,
            "capabilities": self.capabilities,
            "custom_actions": self.custom_actions,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    def to_definition(self) -> AppConnectorDefinition:
        return AppConnectorDefinition(
            connector_id=self.connector_id,
            display_name=self.display_name,
            executable=self.executable,
            process_names=self.process_names,
            fallback_commands=self.fallback_commands,
            experimental=self.experimental,
            capabilities=self.capabilities,
        )


class AppConnectorBuilder:
    def __init__(self, path: Path, logger: JsonlLogger | None = None) -> None:
        self.path = path
        self.logger = logger
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text("{}", encoding="utf-8")
        self._manifests: dict[str, CustomConnectorManifest] = {}
        self.load()

    def load(self) -> None:
        data = json.loads(self.path.read_text(encoding="utf-8") or "{}")
        if not isinstance(data, dict):
            raise ValueError("custom_connectors.json must contain a JSON object.")
        self._manifests = {
            key: CustomConnectorManifest.from_dict(value)
            for key, value in data.items()
            if isinstance(value, dict)
        }

    def save(self) -> None:
        visible = {key: self._manifests[key].to_dict() for key in sorted(self._manifests)}
        self.path.write_text(json.dumps(visible, indent=2, ensure_ascii=False), encoding="utf-8")

    def list_manifests(self) -> list[CustomConnectorManifest]:
        return sorted(self._manifests.values(), key=lambda item: item.connector_id)

    def get(self, connector_id: str) -> CustomConnectorManifest | None:
        return self._manifests.get(connector_id)

    def create_manifest(
        self,
        name: str,
        executable: str = "",
        process_name: str = "",
        fallback_command: str = "",
    ) -> CustomConnectorManifest:
        connector_id = f"custom_{slugify(name)}"
        process_names = [process_name.strip()] if process_name.strip() else []
        fallback_commands = [fallback_command.strip()] if fallback_command.strip() else []
        executable_value = executable.strip()
        if executable_value and not process_names:
            process_names = [Path(executable_value).name]
        manifest = CustomConnectorManifest(
            connector_id=connector_id,
            display_name=name.strip(),
            executable=executable_value,
            process_names=process_names,
            fallback_commands=fallback_commands,
            experimental=True,
            capabilities=["status", "launch"],
        )
        self._manifests[connector_id] = manifest
        self.save()
        if self.logger is not None:
            self.logger.memory({"event": "custom_connector_created", "manifest": manifest.to_dict()})
        return manifest

    def teach_action(self, connector_id: str, phrase: str, expansion: str) -> CustomConnectorManifest:
        manifest = self._manifests.get(connector_id)
        if manifest is None:
            raise KeyError(f"Custom connector not found: {connector_id}")
        actions = dict(manifest.custom_actions)
        actions[phrase.strip()] = expansion.strip()
        updated = CustomConnectorManifest(
            connector_id=manifest.connector_id,
            display_name=manifest.display_name,
            executable=manifest.executable,
            process_names=manifest.process_names,
            fallback_commands=manifest.fallback_commands,
            experimental=manifest.experimental,
            capabilities=manifest.capabilities,
            custom_actions=actions,
            created_at=manifest.created_at,
            updated_at=_now(),
        )
        self._manifests[connector_id] = updated
        self.save()
        if self.logger is not None:
            self.logger.memory({"event": "custom_connector_action_taught", "manifest": updated.to_dict()})
        return updated

    def inspect_process(self, process_name: str) -> list[dict[str, Any]]:
        wanted = process_name.strip().lower()
        if not wanted:
            raise ValueError("Process name cannot be empty.")
        matches: list[dict[str, Any]] = []
        for process in psutil.process_iter(["pid", "name", "exe", "cmdline"]):
            try:
                name = str(process.info.get("name") or "")
                if name.lower() == wanted:
                    matches.append(
                        {
                            "pid": process.info.get("pid"),
                            "name": name,
                            "exe": process.info.get("exe"),
                            "cmdline": process.info.get("cmdline") or [],
                        }
                    )
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        return matches

    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name="app_connector_builder",
            status=FeatureStatus.WORKING,
            message=f"{len(self._manifests)} custom connector manifest(s) loaded.",
            details={"count": len(self._manifests), "path": str(self.path)},
        )
