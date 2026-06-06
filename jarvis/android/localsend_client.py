from __future__ import annotations

import subprocess

from jarvis.backend.process_utils import resolve_executable
from jarvis.backend.config import JarvisConfig
from jarvis.backend.status import FeatureStatus, HealthCheck


class LocalSendClient:
    def __init__(self, config: JarvisConfig) -> None:
        self.config = config

    def app_executable(self) -> str | None:
        return resolve_executable(self.config.localsend_app_path, "localsend")

    def cli_executable(self) -> str | None:
        return resolve_executable(self.config.localsend_cli_path, "localsend")

    def health_check(self) -> HealthCheck:
        app = self.app_executable()
        cli = self.cli_executable()
        if cli:
            return HealthCheck(
                name="android_localsend",
                status=FeatureStatus.PARTIAL,
                message="LocalSend executable is available. Direct send needs explicit CLI support/configuration.",
                details={"cli": cli, "app": app},
            )
        if app:
            return HealthCheck(
                name="android_localsend",
                status=FeatureStatus.PARTIAL,
                message="LocalSend app launcher is configured. Direct send is not exposed as working.",
                details={"app": app},
            )
        return HealthCheck(
            name="android_localsend",
            status=FeatureStatus.NOT_CONFIGURED,
            message="LocalSend app or CLI path is not configured.",
        )

    def launch(self) -> dict[str, object]:
        executable = self.app_executable() or self.cli_executable()
        if executable is None:
            raise RuntimeError("LocalSend executable is not configured or on PATH.")
        process = subprocess.Popen([executable], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        return {"pid": process.pid, "executable": executable, "verified": process.poll() is None}
