from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class FeatureStatus(str, Enum):
    WORKING = "WORKING"
    PARTIAL = "PARTIAL"
    NOT_CONFIGURED = "NOT_CONFIGURED"
    COMING_SOON = "COMING_SOON"
    DISABLED = "DISABLED"
    ERROR = "ERROR"
    UNSUPPORTED = "UNSUPPORTED"


@dataclass(frozen=True)
class HealthCheck:
    name: str
    status: FeatureStatus
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status.value,
            "message": self.message,
            "details": self.details,
        }
