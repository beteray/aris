from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from jarvis.android.process_utils import resolve_executable, run_command
from jarvis.backend.config import JarvisConfig
from jarvis.backend.status import FeatureStatus, HealthCheck


@dataclass(frozen=True)
class AdbDevice:
    serial: str
    state: str
    details: str = ""

    def to_dict(self) -> dict[str, str]:
        return {"serial": self.serial, "state": self.state, "details": self.details}


def parse_adb_devices(output: str) -> list[AdbDevice]:
    devices: list[AdbDevice] = []
    for raw_line in output.splitlines():
        line = raw_line.strip()
        if not line or line.lower().startswith("list of devices"):
            continue
        parts = line.split(maxsplit=2)
        if len(parts) >= 2:
            devices.append(
                AdbDevice(
                    serial=parts[0],
                    state=parts[1],
                    details=parts[2] if len(parts) == 3 else "",
                )
            )
    return devices


class AdbBridge:
    def __init__(self, config: JarvisConfig) -> None:
        self.config = config

    def executable(self) -> str | None:
        return resolve_executable(self.config.adb_path, "adb")

    def list_devices(self) -> list[AdbDevice]:
        adb = self.executable()
        if adb is None:
            raise RuntimeError("ADB executable is not configured or on PATH.")
        result = run_command([adb, "devices", "-l"], timeout_seconds=10)
        if result.returncode != 0:
            raise RuntimeError(result.stderr or result.stdout or "adb devices failed.")
        return parse_adb_devices(result.stdout)

    def selected_device(self) -> AdbDevice | None:
        devices = self.list_devices()
        configured = self.config.adb_device_id
        if configured:
            return next((device for device in devices if device.serial == configured), None)
        return next((device for device in devices if device.state == "device"), None)

    def health_check(self) -> HealthCheck:
        adb = self.executable()
        if adb is None:
            return HealthCheck(
                name="android_adb",
                status=FeatureStatus.NOT_CONFIGURED,
                message="ADB executable was not found. Configure android.adb.adb_path or add adb to PATH.",
            )
        try:
            devices = self.list_devices()
        except Exception as exc:
            return HealthCheck(
                name="android_adb",
                status=FeatureStatus.ERROR,
                message=str(exc),
                details={"adb": adb},
            )
        authorized = [device for device in devices if device.state == "device"]
        if authorized:
            return HealthCheck(
                name="android_adb",
                status=FeatureStatus.WORKING,
                message=f"{len(authorized)} authorized ADB device(s) detected.",
                details={"adb": adb, "devices": [device.to_dict() for device in devices]},
            )
        return HealthCheck(
            name="android_adb",
            status=FeatureStatus.PARTIAL,
            message="ADB is available, but no authorized Android device is connected.",
            details={"adb": adb, "devices": [device.to_dict() for device in devices]},
        )

    def push_file(self, source: Path, remote_path: str | None = None) -> dict[str, object]:
        adb = self.executable()
        if adb is None:
            raise RuntimeError("ADB executable is not configured or on PATH.")
        source_path = source.expanduser().resolve()
        if not source_path.exists() or not source_path.is_file():
            raise FileNotFoundError(f"Source file does not exist: {source_path}")
        device = self.selected_device()
        if device is None or device.state != "device":
            raise RuntimeError("No authorized ADB device is connected.")
        destination = remote_path or f"/sdcard/Download/{source_path.name}"
        command = [adb, "-s", device.serial, "push", str(source_path), destination]
        result = run_command(command, timeout_seconds=60)
        if result.returncode != 0:
            raise RuntimeError(result.stderr or result.stdout or "adb push failed.")
        return {
            "device": device.to_dict(),
            "source": str(source_path),
            "remote_path": destination,
            "stdout": result.stdout,
            "verified": True,
        }

    def path_available(self) -> str | None:
        return self.executable()
