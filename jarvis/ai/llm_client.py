from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from jarvis.backend.status import FeatureStatus


@dataclass(frozen=True)
class ChatResponse:
    status: FeatureStatus
    message: str
    data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status.value,
            "message": self.message,
            "data": self.data,
        }
