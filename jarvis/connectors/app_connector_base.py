from __future__ import annotations

import os
import urllib.parse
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
    aliases: list[str] = field(default_factory=list)
    category: str = "application"
    executable: str = ""
    process_names: list[str] = field(default_factory=list)
    fallback_commands: list[str] = field(default_factory=list)
    experimental: bool = False
    capabilities: list[str] = field(default_factory=lambda: ["status", "launch"])
    auth_required: bool = False
    risk_levels: dict[str, str] = field(default_factory=lambda: {"status": "READ_ONLY", "launch": "LOW_RISK"})
    confirmation: dict[str, str | None] = field(default_factory=dict)
    verification: dict[str, str] = field(default_factory=lambda: {"launch": "process_running_if_possible"})
    fallbacks: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)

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
            aliases=[str(item).strip() for item in data.get("aliases", []) if str(item).strip()],
            category=str(data.get("category", "application")),
            executable=str(data.get("executable", "")).strip(),
            process_names=[str(item).strip() for item in data.get("process_names", []) if str(item).strip()],
            fallback_commands=[str(item).strip() for item in data.get("fallback_commands", []) if str(item).strip()],
            experimental=bool(data.get("experimental", False)),
            capabilities=[str(item) for item in data.get("capabilities", ["status", "launch"])],
            auth_required=bool(data.get("auth_required", False)),
            risk_levels={str(k): str(v) for k, v in data.get("risk_levels", {"status": "READ_ONLY", "launch": "LOW_RISK"}).items()},
            confirmation={str(k): (None if v is None else str(v)) for k, v in data.get("confirmation", {}).items()},
            verification={str(k): str(v) for k, v in data.get("verification", {"launch": "process_running_if_possible"}).items()},
            fallbacks=[str(item).strip() for item in data.get("fallbacks", []) if str(item).strip()],
            limitations=[str(item).strip() for item in data.get("limitations", []) if str(item).strip()],
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "connector_id": self.connector_id,
            "display_name": self.display_name,
            "aliases": self.aliases,
            "category": self.category,
            "executable": self.executable,
            "process_names": self.process_names,
            "fallback_commands": self.fallback_commands,
            "experimental": self.experimental,
            "capabilities": self.capabilities,
            "auth_required": self.auth_required,
            "risk_levels": self.risk_levels,
            "confirmation": self.confirmation,
            "verification": self.verification,
            "fallbacks": self.fallbacks,
            "limitations": self.limitations,
        }


class ApplicationConnector(BaseConnector):
    def __init__(self, definition: AppConnectorDefinition, config: JarvisConfig) -> None:
        self.definition = definition
        self.config = config
        self.connector_id = definition.connector_id
        self.display_name = definition.display_name
        self.aliases = definition.aliases
        self.category = definition.category
        self.capabilities = definition.capabilities
        self.auth_required = definition.auth_required
        self.risk_levels = definition.risk_levels
        self.confirmation = definition.confirmation
        self.verification = definition.verification
        self.fallbacks = definition.fallbacks
        self.limitations = definition.limitations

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
            "metadata": self.metadata(),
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
        running_before = self.running_processes()
        args = [target, *(extra_args or [])]
        process = subprocess.Popen(
            args,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            close_fds=True,
        )
        time.sleep(0.25)
        still_running = process.poll() is None
        running_after = self.running_processes()
        launched_executable_verified = still_running and Path(target).suffix.casefold() == ".exe"
        verified = bool(running_after) or launched_executable_verified
        verification_method = "configured_process_detected" if running_after else "launched_executable_running" if launched_executable_verified else "unverified"
        return {
            "connector_id": self.connector_id,
            "display_name": self.display_name,
            "target": target,
            "args": args,
            "pid": process.pid,
            "verified": verified,
            "verification_method": verification_method,
            "running_before": running_before,
            "running_after": running_after,
            "verification_note": (
                "Configured application process was detected after launch."
                if running_after
                else "Launched executable process is running after launch."
                if launched_executable_verified
                else "Process exited immediately and no configured application process was detected."
            ),
        }

    def status(self) -> dict[str, Any]:
        return {
            "connector_id": self.connector_id,
            "display_name": self.display_name,
            "definition": self.definition.to_dict(),
            "metadata": self.metadata(),
            "health": self.health_check().to_dict(),
        }

    def search(self, query: str) -> dict[str, Any]:
        if "search" not in self.definition.capabilities:
            raise RuntimeError(f"{self.display_name} does not expose a configured search capability.")
        encoded = urllib.parse.quote(query.strip())
        if not encoded:
            raise ValueError("Search query cannot be empty.")
        return {
            "connector_id": self.connector_id,
            "query": query,
            "capability_status": "PARTIAL",
            "verified": True,
            "playback_started": False,
            "message": "Search fallback was prepared only; playback was not claimed.",
        }
