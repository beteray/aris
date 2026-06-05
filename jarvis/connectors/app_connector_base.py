from __future__ import annotations

import os
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import psutil

from jarvis.backend.config import JarvisConfig
from jarvis.backend.status import FeatureStatus, HealthCheck
from jarvis.connectors.base_connector import BaseConnector


@dataclass(frozen=True)
class AppConnectorDefinition:
    connector_id: str
    display_name: str
    executable: str = ""
    process_names: list[str] = field(default_factory=list)
    fallback_commands: list[str] = field(default_factory=list)
    experimental: bool = False
    capabilities: list[str] = field(default_factory=lambda: ["status", "launch"])

    @classmethod
    def from_config(
        cls,
        connector_id: str,
        display_name: str,
        data: dict[str, Any],
    ) -> "AppConnectorDefinition":
        return cls(
            connector_id=connector_id,
            display_name=str(data.get("display_name", display_name)),
            executable=str(data.get("executable", "")).strip(),
            process_names=[str(item).strip() for item in data.get("process_names", []) if str(item).strip()],
            fallback_commands=[str(item).strip() for item in data.get("fallback_commands", []) if str(item).strip()],
            experimental=bool(data.get("experimental", False)),
            capabilities=[str(item) for item in data.get("capabilities", ["status", "launch"])],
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
        }


class ApplicationConnector(BaseConnector):
    def __init__(self, definition: AppConnectorDefinition, config: JarvisConfig) -> None:
        self.definition = definition
        self.config = config
        self.connector_id = definition.connector_id
        self.display_name = definition.display_name

    def configured_launch_target(self) -> str | None:
        if self.definition.executable:
            expanded = Path(os.path.expandvars(self.definition.executable)).expanduser()
            if expanded.exists():
                return str(expanded)
            found = shutil.which(self.definition.executable)
            if found:
                return found
            return None
        for command in self.definition.fallback_commands:
            found = shutil.which(command)
            if found:
                return found
        return None

    def running_processes(self) -> list[dict[str, Any]]:
        process_names = {name.lower() for name in self.definition.process_names}
        if not process_names:
            return []
        matches: list[dict[str, Any]] = []
        for process in psutil.process_iter(["pid", "name", "exe"]):
            try:
                name = str(process.info.get("name") or "")
                if name.lower() in process_names:
                    matches.append(
                        {
                            "pid": process.info.get("pid"),
                            "name": name,
                            "exe": process.info.get("exe"),
                        }
                    )
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        return matches

    def health_check(self) -> HealthCheck:
        running = self.running_processes()
        launch_target = self.configured_launch_target()
        details = {
            "launch_target": launch_target,
            "process_names": self.definition.process_names,
            "fallback_commands": self.definition.fallback_commands,
            "experimental": self.definition.experimental,
            "capabilities": self.definition.capabilities,
        }
        if running:
            return HealthCheck(
                name=self.connector_id,
                status=FeatureStatus.WORKING,
                message=f"{self.display_name} process is running.",
                details={**details, "running": running},
            )
        if launch_target is not None:
            return HealthCheck(
                name=self.connector_id,
                status=FeatureStatus.PARTIAL,
                message=f"{self.display_name} can be launched, but no process is currently detected.",
                details=details,
            )
        return HealthCheck(
            name=self.connector_id,
            status=FeatureStatus.NOT_CONFIGURED,
            message=f"{self.display_name} executable was not found or configured.",
            details=details,
        )

    def launch(self, extra_args: list[str] | None = None) -> dict[str, Any]:
        target = self.configured_launch_target()
        if target is None:
            raise RuntimeError(f"{self.display_name} executable is not configured or on PATH.")
        args = [target, *(extra_args or [])]
        process = subprocess.Popen(
            args,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            close_fds=True,
        )
        time.sleep(0.15)
        still_running = process.poll() is None
        return {
            "connector_id": self.connector_id,
            "display_name": self.display_name,
            "target": target,
            "args": args,
            "pid": process.pid,
            "verified": still_running,
            "verification_note": (
                "Process is running after launch."
                if still_running
                else "Process exited immediately after launch; app may have delegated startup."
            ),
        }

    def status(self) -> dict[str, Any]:
        return {
            "connector_id": self.connector_id,
            "display_name": self.display_name,
            "definition": self.definition.to_dict(),
            "health": self.health_check().to_dict(),
        }
