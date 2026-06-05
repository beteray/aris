from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ConnectorManifest:
    id: str
    name: str
    status: str
    phase: int
    details: dict[str, Any] = field(default_factory=dict)
