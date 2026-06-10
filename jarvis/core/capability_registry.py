from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from jarvis.backend.permissions import RiskLevel
from jarvis.core.result import CoreStatus


StatusProvider = Callable[[], CoreStatus]


@dataclass(frozen=True)
class Capability:
    capability_id: str
    name: str
    description: str
    owner: str
    command_examples: list[str]
    status_provider: StatusProvider
    risk: RiskLevel
    requires_confirmation: bool
    tool_name: str | None = None
    undo_supported: bool = False
    configuration_requirements: list[str] = field(default_factory=list)

    @property
    def status(self) -> CoreStatus:
        return self.status_provider()

    def to_dict(self, status: CoreStatus | None = None) -> dict[str, Any]:
        current_status = status or self.status
        return {
            "capability_id": self.capability_id,
            "name": self.name,
            "description": self.description,
            "owner": self.owner,
            "command_examples": self.command_examples,
            "status": current_status.value,
            "risk": self.risk.value,
            "requires_confirmation": self.requires_confirmation,
            "tool_name": self.tool_name,
            "undo_supported": self.undo_supported,
            "configuration_requirements": self.configuration_requirements,
            "implemented": current_status not in {CoreStatus.UNSUPPORTED},
        }


class CapabilityRegistry:
    def __init__(self) -> None:
        self._capabilities: dict[str, Capability] = {}

    def register(self, capability: Capability) -> None:
        if capability.capability_id in self._capabilities:
            raise ValueError(f"Capability already registered: {capability.capability_id}")
        self._capabilities[capability.capability_id] = capability

    def get(self, capability_id: str) -> Capability | None:
        return self._capabilities.get(capability_id)

    def list(self) -> list[Capability]:
        return sorted(self._capabilities.values(), key=lambda item: item.capability_id)

    def grouped(self) -> dict[str, list[dict[str, Any]]]:
        groups = {status.value: [] for status in CoreStatus}
        for capability in self.list():
            status = capability.status
            groups[status.value].append(capability.to_dict(status))
        return groups

    def to_dict(self) -> list[dict[str, Any]]:
        return [capability.to_dict() for capability in self.list()]
