from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path

from jarvis.backend.config import JarvisConfig
from jarvis.backend.status import FeatureStatus, HealthCheck


def _safe_name(value: str) -> str:
    keep = []
    for char in value.strip():
        keep.append(char if char.isalnum() or char in {"-", "_", "."} else "_")
    name = "".join(keep).strip("_")
    return name[:80] or "jarvis"


class SyncthingBridge:
    def __init__(self, config: JarvisConfig) -> None:
        self.config = config

    @property
    def shared_folder(self) -> Path | None:
        return self.config.syncthing_shared_folder

    @property
    def inbox_folder(self) -> Path:
        folder = self.shared_folder
        if folder is None:
            raise RuntimeError("Syncthing shared folder is not configured.")
        return folder / "Jarvis_Android_Inbox"

    def health_check(self) -> HealthCheck:
        folder = self.shared_folder
        if folder is None:
            return HealthCheck(
                name="android_syncthing",
                status=FeatureStatus.NOT_CONFIGURED,
                message="Syncthing shared folder is not configured.",
            )
        if not folder.exists():
            return HealthCheck(
                name="android_syncthing",
                status=FeatureStatus.ERROR,
                message="Configured Syncthing shared folder does not exist.",
                details={"shared_folder": str(folder)},
            )
        if not folder.is_dir():
            return HealthCheck(
                name="android_syncthing",
                status=FeatureStatus.ERROR,
                message="Configured Syncthing shared folder is not a directory.",
                details={"shared_folder": str(folder)},
            )
        try:
            self.inbox_folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            return HealthCheck(
                name="android_syncthing",
                status=FeatureStatus.ERROR,
                message=f"Could not create Jarvis inbox in Syncthing folder: {exc}",
                details={"shared_folder": str(folder)},
            )
        return HealthCheck(
            name="android_syncthing",
            status=FeatureStatus.WORKING,
            message="Syncthing shared folder is ready for Jarvis drop-off files.",
            details={"shared_folder": str(folder), "inbox": str(self.inbox_folder)},
        )

    def send_text(self, title: str, text: str) -> dict[str, object]:
        if not text.strip():
            raise ValueError("Text cannot be empty.")
        health = self.health_check()
        if health.status != FeatureStatus.WORKING:
            raise RuntimeError(health.message)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        path = self.inbox_folder / f"{timestamp}_{_safe_name(title)}.txt"
        content = f"{title.strip() or 'Jarvis'}\n\n{text.strip()}\n"
        path.write_text(content, encoding="utf-8")
        return {
            "provider": "syncthing",
            "path": str(path),
            "verified": path.exists(),
        }

    def send_file(self, source: Path) -> dict[str, object]:
        health = self.health_check()
        if health.status != FeatureStatus.WORKING:
            raise RuntimeError(health.message)
        source_path = source.expanduser().resolve()
        if not source_path.exists() or not source_path.is_file():
            raise FileNotFoundError(f"Source file does not exist: {source_path}")
        files_dir = self.inbox_folder / "files"
        files_dir.mkdir(parents=True, exist_ok=True)
        destination = files_dir / source_path.name
        if destination.exists():
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            destination = files_dir / f"{stamp}_{source_path.name}"
        shutil.copy2(source_path, destination)
        return {
            "provider": "syncthing",
            "source": str(source_path),
            "path": str(destination),
            "verified": destination.exists(),
        }
