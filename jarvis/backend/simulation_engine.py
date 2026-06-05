from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from jarvis.backend.action_broker import ActionBroker
from jarvis.backend.action_types import ActionResult
from jarvis.backend.status import FeatureStatus, HealthCheck


@dataclass
class SimulationEngine:
    broker: ActionBroker

    def simulate_action(
        self,
        tool_name: str,
        args: dict[str, Any],
        original_command: str = "",
    ) -> ActionResult:
        return self.broker.simulate(tool_name=tool_name, args=args, original_command=original_command)

    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name="simulation_engine",
            status=FeatureStatus.WORKING,
            message="Simulation validates tools and permissions without executing handlers.",
        )
