from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from jarvis.backend.status import FeatureStatus, HealthCheck


@dataclass(frozen=True)
class ModePlan:
    mode: str
    title: str
    steps: list[dict[str, Any]]
    limitations: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "title": self.title,
            "hidden_automation": False,
            "executes_now": False,
            "steps": self.steps,
            "limitations": self.limitations,
        }


class ModePlanner:
    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name="mode_planner",
            status=FeatureStatus.PARTIAL,
            message="Mode planners create visible plans only; they do not execute a complete mode.",
            details={"modes": ["gaming", "streaming", "focus", "school"], "hidden_automation": False, "executes_now": False},
        )

    def plan(self, mode: str) -> ModePlan:
        clean = mode.strip().lower()
        if clean == "gaming":
            return ModePlan(
                mode="gaming",
                title="Gaming mode plan",
                steps=[
                    self._step("app_connector.status", {"connector_id": "game_launcher"}, "READ_ONLY"),
                    self._step("app_connector.status", {"connector_id": "discord"}, "READ_ONLY"),
                    self._step("app_connector.launch", {"connector_id": "game_launcher"}, "LOW_RISK"),
                ],
                limitations=[
                    "Specific game launch requires explicit Game Launcher configuration.",
                    "No apps are closed and no system/game settings are changed.",
                ],
            )
        if clean == "streaming":
            return ModePlan(
                mode="streaming",
                title="Streaming mode plan",
                steps=[
                    self._step("app_connector.status", {"connector_id": "obs"}, "READ_ONLY"),
                    self._step("app_connector.launch", {"connector_id": "obs"}, "LOW_RISK"),
                    self._step(
                        None,
                        {"connector_id": "obs", "capability": "start_stream"},
                        "HIGH_RISK",
                        capability_status=FeatureStatus.NOT_CONFIGURED.value,
                        requires_confirmation=True,
                    ),
                ],
                limitations=[
                    "OBS WebSocket/start-stream control is not configured.",
                    "Streaming is never started silently.",
                ],
            )
        if clean == "focus":
            return ModePlan(
                mode="focus",
                title="Focus mode plan",
                steps=[
                    self._step("system.status", {}, "READ_ONLY"),
                    self._step("coding.project_info", {}, "READ_ONLY"),
                    self._step("today.next_step", {}, "READ_ONLY"),
                ],
                limitations=[
                    "No apps are closed and no notification/settings changes are made.",
                    "Focus mode only prepares suggested brokered steps.",
                ],
            )
        if clean == "school":
            return ModePlan(
                mode="school",
                title="School mode plan",
                steps=[
                    self._step("today.snapshot", {}, "READ_ONLY"),
                    self._step("notes.list", {"limit": 5}, "READ_ONLY"),
                    self._step("browser.search", {"query": "school notes"}, "READ_ONLY"),
                ],
                limitations=[
                    "Browser search requires configured SearXNG.",
                    "No calendar, classroom, or account integrations are claimed.",
                ],
            )
        raise ValueError(f"Unknown mode planner: {mode}")

    def _step(
        self,
        tool_name: str | None,
        args: dict[str, Any],
        risk: str,
        capability_status: str = FeatureStatus.PARTIAL.value,
        requires_confirmation: bool | None = None,
    ) -> dict[str, Any]:
        if requires_confirmation is None:
            requires_confirmation = risk in {"MEDIUM_RISK", "HIGH_RISK", "CRITICAL_RISK"}
        return {
            "tool_name": tool_name,
            "args": args,
            "risk": risk,
            "requires_confirmation": requires_confirmation,
            "capability_status": capability_status,
            "executes_now": False,
        }
