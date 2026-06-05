from __future__ import annotations

from typing import Any

from jarvis.backend.status import FeatureStatus, HealthCheck
from jarvis.connectors.base_connector import BaseConnector


class ConnectorRegistry:
    def __init__(self) -> None:
        self._connectors: dict[str, BaseConnector] = {}

    def register(self, connector: BaseConnector) -> None:
        if connector.connector_id in self._connectors:
            raise ValueError(f"Connector already registered: {connector.connector_id}")
        self._connectors[connector.connector_id] = connector

    def get(self, connector_id: str) -> BaseConnector | None:
        return self._connectors.get(connector_id)

    def list_connectors(self) -> list[BaseConnector]:
        return sorted(self._connectors.values(), key=lambda item: item.connector_id)

    def health_checks(self) -> list[HealthCheck]:
        checks: list[HealthCheck] = []
        for connector in self.list_connectors():
            try:
                checks.append(connector.health_check())
            except Exception as exc:
                checks.append(
                    HealthCheck(
                        name=connector.connector_id,
                        status=FeatureStatus.ERROR,
                        message=str(exc),
                    )
                )
        return checks

    def to_dict(self) -> list[dict[str, Any]]:
        return [
            {
                "id": connector.connector_id,
                "name": connector.display_name,
                "health": connector.health_check().to_dict(),
            }
            for connector in self.list_connectors()
        ]
