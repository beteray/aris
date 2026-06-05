from __future__ import annotations

from abc import ABC, abstractmethod

from jarvis.backend.status import HealthCheck


class BaseConnector(ABC):
    connector_id: str
    display_name: str

    @abstractmethod
    def health_check(self) -> HealthCheck:
        raise NotImplementedError
