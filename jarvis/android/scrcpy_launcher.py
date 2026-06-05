from __future__ import annotations

import subprocess

from jarvis.android.adb_bridge import AdbBridge
from jarvis.android.process_utils import resolve_executable
from jarvis.backend.config import JarvisConfig
from jarvis.backend.status import FeatureStatus, HealthCheck


class ScrcpyLauncher:
    def __init__(self, config: JarvisConfig, adb_bridge: AdbBridge) -> None:
        self.config = config
        self.adb_bridge = adb_bridge

    def executable(self) -> str | None:
        return resolve_executable(self.config.scrcpy_path, "scrcpy")

    def health_check(self) -> HealthCheck:
        scrcpy = self.executable()
        if scrcpy is None:
            return HealthCheck(
                name="android_scrcpy",
                status=FeatureStatus.NOT_CONFIGURED,
                message="scrcpy executable was not found. Configure android.scrcpy.scrcpy_path or add scrcpy to PATH.",
            )
        adb_health = self.adb_bridge.health_check()
        if adb_health.status == FeatureStatus.WORKING:
            return HealthCheck(
                name="android_scrcpy",
                status=FeatureStatus.WORKING,
                message="scrcpy is available and an ADB device is connected.",
                details={"scrcpy": scrcpy, "adb": adb_health.details},
            )
        return HealthCheck(
            name="android_scrcpy",
            status=FeatureStatus.PARTIAL,
            message="scrcpy is available, but no authorized ADB device is connected.",
            details={"scrcpy": scrcpy, "adb_status": adb_health.to_dict()},
        )

    def launch(self) -> dict[str, object]:
        scrcpy = self.executable()
        if scrcpy is None:
            raise RuntimeError("scrcpy executable is not configured or on PATH.")
        device = self.adb_bridge.selected_device()
        if device is None or device.state != "device":
            raise RuntimeError("No authorized ADB device is connected.")
        command = [scrcpy, "--serial", device.serial]
        process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        return {
            "pid": process.pid,
            "device": device.to_dict(),
            "command": command,
            "verified": process.poll() is None,
        }
