from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from jarvis.android.process_utils import resolve_executable, run_command
from jarvis.backend.config import JarvisConfig
from jarvis.backend.status import FeatureStatus, HealthCheck


@dataclass(frozen=True)
class KdeConnectDevice:
    id: str

    def to_dict(self) -> dict[str, str]:
        return {"id": self.id}


class KdeConnectBridge:
    def __init__(self, config: JarvisConfig) -> None:
        self.config = config

    def executable(self) -> str | None:
        return resolve_executable(self.config.kde_connect_cli_path, "kdeconnect-cli")

    def list_devices(self) -> list[KdeConnectDevice]:
        cli = self.executable()
        if cli is None:
            raise RuntimeError("kdeconnect-cli is not configured or on PATH.")
        result = run_command([cli, "--list-devices", "--id-only"], timeout_seconds=10)
        if result.returncode != 0:
            raise RuntimeError(result.stderr or result.stdout or "kdeconnect-cli --list-devices failed.")
        return [KdeConnectDevice(id=line.strip()) for line in result.stdout.splitlines() if line.strip()]

    def selected_device_id(self) -> str | None:
        configured = self.config.kde_connect_device_id
        if configured:
            return configured
        devices = self.list_devices()
        return devices[0].id if devices else None

    def health_check(self) -> HealthCheck:
        cli = self.executable()
        if cli is None:
            return HealthCheck(
                name="android_kde_connect",
                status=FeatureStatus.NOT_CONFIGURED,
                message="kdeconnect-cli was not found. Configure android.kde_connect.cli_path or add it to PATH.",
            )
        try:
            devices = self.list_devices()
        except Exception as exc:
            return HealthCheck(
                name="android_kde_connect",
                status=FeatureStatus.ERROR,
                message=str(exc),
                details={"cli": cli},
            )
        if devices:
            return HealthCheck(
                name="android_kde_connect",
                status=FeatureStatus.WORKING,
                message=f"{len(devices)} KDE Connect device id(s) detected.",
                details={"cli": cli, "devices": [device.to_dict() for device in devices]},
            )
        return HealthCheck(
            name="android_kde_connect",
            status=FeatureStatus.PARTIAL,
            message="kdeconnect-cli is available, but no device id was listed.",
            details={"cli": cli},
        )

    def ping(self) -> dict[str, object]:
        cli = self.executable()
        if cli is None:
            raise RuntimeError("kdeconnect-cli is not configured or on PATH.")
        device_id = self.selected_device_id()
        if not device_id:
            raise RuntimeError("No KDE Connect device id is available.")
        result = run_command([cli, "--ping", "--device", device_id], timeout_seconds=10)
        if result.returncode != 0:
            raise RuntimeError(result.stderr or result.stdout or "KDE Connect ping failed.")
        return {"device_id": device_id, "stdout": result.stdout, "verified": True}

    def share(self, path_or_url: str) -> dict[str, object]:
        cli = self.executable()
        if cli is None:
            raise RuntimeError("kdeconnect-cli is not configured or on PATH.")
        device_id = self.selected_device_id()
        if not device_id:
            raise RuntimeError("No KDE Connect device id is available.")
        value = path_or_url.strip()
        if not value:
            raise ValueError("Share target cannot be empty.")
        if not value.startswith(("http://", "https://")):
            path = Path(value).expanduser().resolve()
            if not path.exists():
                raise FileNotFoundError(f"Share file does not exist: {path}")
            value = str(path)
        result = run_command([cli, "--share", value, "--device", device_id], timeout_seconds=30)
        if result.returncode != 0:
            raise RuntimeError(result.stderr or result.stdout or "KDE Connect share failed.")
        return {"device_id": device_id, "shared": value, "stdout": result.stdout, "verified": True}
