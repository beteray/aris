from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from jarvis.backend.status import HealthCheck


class BaseConnector(ABC):
    connector_id: str
    display_name: str
    aliases: list[str] = []
    category: str = "general"
    capabilities: list[str] = ["status"]
    auth_required: bool = False
    risk_levels: dict[str, str] = {}
    confirmation: dict[str, str | None] = {}
    verification: dict[str, str] = {}
    fallbacks: list[str] = []
    limitations: list[str] = []

    @abstractmethod
    def health_check(self) -> HealthCheck:
        raise NotImplementedError

    @property
    def app_id(self) -> str:
        return self.connector_id

    def metadata(self) -> dict[str, Any]:
        return {
            "app_id": self.app_id,
            "connector_id": self.connector_id,
            "display_name": self.display_name,
            "aliases": list(self.aliases),
            "category": self.category,
            "capabilities": list(self.capabilities),
            "auth_required": self.auth_required,
            "risk_levels": dict(self.risk_levels),
            "confirmation": dict(self.confirmation),
            "verification": dict(self.verification),
            "fallbacks": list(self.fallbacks),
            "limitations": list(self.limitations),
        }

    def status(self) -> dict[str, Any]:
        return {
            "connector_id": self.connector_id,
            "display_name": self.display_name,
            "metadata": self.metadata(),
            "health": self.health_check().to_dict(),
        }
