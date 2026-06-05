from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from jarvis.backend.status import FeatureStatus, HealthCheck


ANDROID_CONNECTOR_IDS = {
    "android_ntfy",
    "android_localsend",
    "android_syncthing",
    "android_kde_connect",
    "android_adb",
    "android_scrcpy",
}


@dataclass(frozen=True)
class AndroidStatusReport:
    checks: list[HealthCheck]

    @property
    def working_count(self) -> int:
        return sum(1 for check in self.checks if check.status == FeatureStatus.WORKING)

    @property
    def total_count(self) -> int:
        return len(self.checks)

    def to_dict(self) -> dict[str, Any]:
        return {
            "summary": f"{self.working_count}/{self.total_count} Android bridges working",
            "working_count": self.working_count,
            "total_count": self.total_count,
            "checks": [check.to_dict() for check in self.checks],
        }
