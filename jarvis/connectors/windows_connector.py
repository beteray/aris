from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path
from typing import Any

from jarvis.backend.config import JarvisConfig
from jarvis.backend.status import FeatureStatus, HealthCheck
from jarvis.connectors.base_connector import BaseConnector


class WindowsConnector(BaseConnector):
    connector_id = "windows"
    display_name = "Windows Basic"
    aliases = ["windows", "pc", "komputer"]
    category = "system"
    capabilities = ["status", "launch_app"]
    risk_levels = {"status": "READ_ONLY", "launch_app": "LOW_RISK"}
    verification = {"status": "local_runtime", "launch_app": "windows_launch_request"}
    fallbacks = ["configured apps.aliases command"]
    limitations = ["Advanced app UI control is not implemented."]

    def __init__(self, config: JarvisConfig) -> None:
        self.config = config
        self.app_discovery: Any | None = None

    def bind_app_discovery(self, app_discovery: Any) -> None:
        self.app_discovery = app_discovery

    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name=self.connector_id,
            status=FeatureStatus.WORKING,
            message="Windows basic connector is available.",
            details={"configured_aliases": sorted(self.config.app_aliases), "metadata": self.metadata()},
        )

    def launch_app(self, app_name: str) -> dict[str, Any]:
        if self.app_discovery is not None:
            universal = self.app_discovery.launch(app_name)
            if universal.get("status") in {"VERIFIED", "LAUNCHED_UNVERIFIED"}:
                return {
                    "target": app_name,
                    "method": "universal_app_discovery",
                    "verified": bool(universal.get("verified")),
                    "verification_note": universal.get("message"),
                    "universal_result": universal,
                }
        target = self.config.get_app_target(app_name)
        if not target:
            raise ValueError("App name cannot be empty.")

        expanded = os.path.expandvars(target)
        target_path = Path(expanded).expanduser()
        if target_path.exists() and hasattr(os, "startfile"):
            os.startfile(str(target_path))  # type: ignore[attr-defined]
            return {
                "target": str(target_path),
                "method": "os.startfile",
                "verified": False,
                "verification_note": "Windows accepted the launch request, but no process or window was verified.",
            }

        command = expanded.strip()
        try:
            process = subprocess.Popen(
                [command],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                close_fds=True,
            )
        except FileNotFoundError as exc:
            raise FileNotFoundError(
                f"App target not found: {target}. Add a real executable path or command in data/config.json."
            ) from exc
        except OSError as exc:
            raise OSError(f"Could not launch app target {target}: {exc}") from exc

        time.sleep(0.15)
        still_running = process.poll() is None
        return {
            "target": target,
            "method": "subprocess.Popen",
            "pid": process.pid,
            "verified": still_running,
            "verification_note": (
                "Process is running after launch."
                if still_running
                else "Process exited immediately after launch; Windows may still have handed off the app."
            ),
        }
