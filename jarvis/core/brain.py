from __future__ import annotations

from typing import Any

from jarvis.core.result import CoreResult, CoreStatus


class BrainPlanner:
    """Visible planning interface only; it never executes a plan."""

    def __init__(self, runtime: Any) -> None:
        self.runtime = runtime

    def plan_request(self, text: str, context: dict[str, Any] | None, capabilities: list[dict[str, Any]]) -> CoreResult:
        if self.runtime.task_planner is None:
            return CoreResult(
                status=CoreStatus.NOT_CONFIGURED,
                message="Planner nie jest skonfigurowany.",
                details={"executes_now": False},
                module="brain_planner",
                suggested_next_step="Wybierz konkretną zdolność z core.help.",
            )
        try:
            plan = self.runtime.task_planner.plan(text)
        except ValueError as exc:
            return CoreResult(status=CoreStatus.FAILED, message=str(exc), module="brain_planner")
        return CoreResult(
            status=CoreStatus.PARTIAL,
            message="Przygotowałem widoczny plan. Żaden krok nie został wykonany.",
            details={
                "plan": plan,
                "context": context or {},
                "available_capability_count": len(capabilities),
                "executes_now": False,
            },
            module="brain_planner",
            capability_id="brain.plan",
            suggested_next_step="Wybierz i uruchom konkretny krok przez A.R.I.S. Core.",
        )
