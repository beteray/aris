from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from jarvis.ai.natural_command_understanding import NcuAction, ParsedCommand
from jarvis.backend.action_broker import ActionBroker
from jarvis.backend.action_feedback import with_action_feedback
from jarvis.backend.action_types import ActionResult, ActionStatus
from jarvis.backend.logger import JsonlLogger
from jarvis.backend.simulation_engine import SimulationEngine
from jarvis.backend.status import FeatureStatus, HealthCheck


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class QueueItemStatus(str, Enum):
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    NEEDS_CONFIRMATION = "NEEDS_CONFIRMATION"
    BLOCKED = "BLOCKED"
    ERROR = "ERROR"
    NOT_CONFIGURED = "NOT_CONFIGURED"
    SIMULATED = "SIMULATED"


@dataclass
class QueueItem:
    id: str
    action: NcuAction
    status: QueueItemStatus = QueueItemStatus.PENDING
    result: dict[str, Any] | None = None
    created_at: str = field(default_factory=_now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "action": self.action.to_dict(),
            "status": self.status.value,
            "result": self.result,
            "created_at": self.created_at,
        }


class ActionQueue:
    def __init__(self, broker: ActionBroker, simulation_engine: SimulationEngine, logger: JsonlLogger) -> None:
        self.broker = broker
        self.simulation_engine = simulation_engine
        self.logger = logger
        self._items: list[QueueItem] = []
        self._pending_confirmation: QueueItem | None = None

    def run_parsed_command(
        self,
        parsed: ParsedCommand,
        simulate: bool = False,
        confirmed: bool = False,
        confirmation_kind: str | None = None,
    ) -> dict[str, Any]:
        if parsed.clarification_needed:
            return {
                "status": "CLARIFICATION_NEEDED",
                "message": parsed.clarification_question,
                "parsed": parsed.to_dict(),
                "items": [],
            }
        if not parsed.actions:
            return {
                "status": "NO_ACTION",
                "message": parsed.spoken_response,
                "parsed": parsed.to_dict(),
                "items": [],
            }

        items = [QueueItem(id=str(uuid.uuid4()), action=action) for action in parsed.actions]
        self._items.extend(items)
        completed: list[QueueItem] = []
        for item in items:
            result = self._run_item(
                item,
                parsed.original_text,
                simulate=simulate,
                confirmed=confirmed,
                confirmation_kind=confirmation_kind,
            )
            completed.append(item)
            if result.status == ActionStatus.NEEDS_CONFIRMATION:
                self._pending_confirmation = item
                break
        status = self._summarize_status(completed)
        payload = {
            "status": status,
            "message": self._message_for_status(status, parsed),
            "parsed": parsed.to_dict(),
            "items": [item.to_dict() for item in completed],
            "pending_confirmation": self._pending_confirmation.to_dict() if self._pending_confirmation else None,
        }
        self.logger.action({"event": "queue_run", "simulate": simulate, "result": payload})
        return payload

    def confirm_pending(self, confirmation_kind: str | None = None) -> dict[str, Any]:
        item = self._pending_confirmation
        if item is None:
            return {"status": "NO_PENDING_CONFIRMATION", "message": "No action is waiting for confirmation."}
        self._pending_confirmation = None
        result = self._run_item(
            item,
            item.action.original_text or "",
            simulate=False,
            confirmed=True,
            confirmation_kind=confirmation_kind or item.action.required_confirmation,
        )
        return {
            "status": item.status.value,
            "message": result.message,
            "item": item.to_dict(),
        }

    def pending_confirmation(self) -> QueueItem | None:
        return self._pending_confirmation

    def cancel_pending(self) -> dict[str, Any]:
        item = self._pending_confirmation
        self._pending_confirmation = None
        return {
            "status": "CANCELLED" if item is not None else "NOTHING_TO_CANCEL",
            "message": "Pending action cancelled." if item is not None else "No pending action to cancel.",
            "item": item.to_dict() if item is not None else None,
        }

    def recent(self, limit: int = 20) -> list[QueueItem]:
        return self._items[-max(1, min(limit, 100)) :]

    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name="action_queue",
            status=FeatureStatus.WORKING,
            message=f"{len(self._items)} queued action records retained.",
            details={"pending_confirmation": self._pending_confirmation is not None},
        )

    def _run_item(
        self,
        item: QueueItem,
        original_command: str,
        simulate: bool,
        confirmed: bool,
        confirmation_kind: str | None,
    ) -> ActionResult:
        if not item.action.implemented or not item.action.tool_name:
            result = ActionResult(
                action_id=item.id,
                tool_name=item.action.tool_name or item.action.intent,
                status=ActionStatus.NOT_CONFIGURED,
                message=f"{item.action.intent} is recognized but not implemented in this phase.",
                data={"target": item.action.target},
                requires_confirmation=item.action.requires_confirmation,
                required_confirmation=item.action.required_confirmation,
            )
            result = with_action_feedback(result)
        elif simulate:
            result = self.simulation_engine.simulate_action(
                item.action.tool_name,
                {
                    **item.action.args,
                    "__parsed_intent": item.action.intent,
                    "__action_plan": item.action.to_dict(),
                },
                original_command=original_command,
            )
        else:
            result = self.broker.execute(
                item.action.tool_name,
                args={
                    **item.action.args,
                    "__parsed_intent": item.action.intent,
                    "__action_plan": item.action.to_dict(),
                },
                original_command=original_command,
                confirmed=confirmed,
                confirmation_kind=confirmation_kind,
            )
        item.result = result.to_dict()
        item.status = self._queue_status_for_result(result, simulate)
        return result

    def _queue_status_for_result(self, result: ActionResult, simulate: bool) -> QueueItemStatus:
        if simulate and result.status == ActionStatus.SUCCESS:
            return QueueItemStatus.SIMULATED
        if result.status == ActionStatus.SUCCESS:
            return QueueItemStatus.COMPLETED
        if result.status == ActionStatus.NEEDS_CONFIRMATION:
            return QueueItemStatus.NEEDS_CONFIRMATION
        if result.status == ActionStatus.NOT_CONFIGURED:
            return QueueItemStatus.NOT_CONFIGURED
        if result.status == ActionStatus.BLOCKED:
            return QueueItemStatus.BLOCKED
        return QueueItemStatus.ERROR

    def _summarize_status(self, items: list[QueueItem]) -> str:
        statuses = {item.status for item in items}
        if QueueItemStatus.NEEDS_CONFIRMATION in statuses:
            return "NEEDS_CONFIRMATION"
        if QueueItemStatus.ERROR in statuses:
            return "ERROR"
        if QueueItemStatus.BLOCKED in statuses:
            return "BLOCKED"
        if QueueItemStatus.NOT_CONFIGURED in statuses:
            return "PARTIAL"
        if statuses == {QueueItemStatus.SIMULATED}:
            return "SIMULATED"
        if statuses == {QueueItemStatus.COMPLETED}:
            return "SUCCESS"
        return "PARTIAL"

    def _message_for_status(self, status: str, parsed: ParsedCommand) -> str:
        messages = {
            "NEEDS_CONFIRMATION": "Action is waiting for confirmation.",
            "ERROR": "One or more actions failed.",
            "BLOCKED": "One or more actions were blocked by safety rules.",
            "PARTIAL": "Some actions completed or were recognized, but at least one is not configured.",
            "SIMULATED": "Simulation completed without executing actions.",
            "SUCCESS": parsed.spoken_response,
        }
        return messages.get(status, parsed.spoken_response)
