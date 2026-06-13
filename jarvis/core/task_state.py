"""Authoritative task execution state and transition guards for CORE-5A."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from jarvis.backend.action_types import ActionResult, ActionStatus
from jarvis.backend.permissions import RiskLevel


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class TaskState(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    PAUSED_CONFIRMATION = "PAUSED_CONFIRMATION"
    PAUSED_CAPABILITY_GAP = "PAUSED_CAPABILITY_GAP"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class TaskStepState(str, Enum):
    PENDING = "PENDING"
    READY = "READY"
    EXECUTING = "EXECUTING"
    WAITING_CONFIRMATION = "WAITING_CONFIRMATION"
    BLOCKED_CAPABILITY_GAP = "BLOCKED_CAPABILITY_GAP"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class StateTransitionError(ValueError):
    """Raised when code attempts an illegal or unevidenced transition."""


@dataclass(frozen=True)
class BrokerResultRecord:
    """Immutable evidence copied from an ActionBroker ActionResult."""

    action_id: str
    tool_name: str
    status: ActionStatus
    message: str
    data: dict[str, Any] = field(default_factory=dict)
    verification: dict[str, Any] = field(default_factory=dict)
    requires_confirmation: bool = False
    required_confirmation: str | None = None
    recorded_at: str = field(default_factory=utc_now)

    @classmethod
    def from_action_result(cls, result: ActionResult) -> "BrokerResultRecord":
        if not result.action_id or not result.tool_name:
            raise StateTransitionError("Broker result must include action_id and tool_name.")
        return cls(
            action_id=result.action_id,
            tool_name=result.tool_name,
            status=result.status,
            message=result.message,
            data=dict(result.data),
            verification=dict(result.verification),
            requires_confirmation=result.requires_confirmation,
            required_confirmation=result.required_confirmation,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "action_id": self.action_id,
            "tool_name": self.tool_name,
            "status": self.status.value,
            "message": self.message,
            "data": self.data,
            "verification": self.verification,
            "requires_confirmation": self.requires_confirmation,
            "required_confirmation": self.required_confirmation,
            "recorded_at": self.recorded_at,
        }


@dataclass
class StepRecord:
    step_id: str
    order: int
    description: str
    capability_id: str | None
    inputs: dict[str, Any] = field(default_factory=dict)
    state: TaskStepState = TaskStepState.PENDING
    risk: RiskLevel = RiskLevel.READ_ONLY
    requires_confirmation: bool = False
    tool_name: str | None = None
    outputs: dict[str, Any] = field(default_factory=dict)
    broker_result: BrokerResultRecord | None = None
    confirmation_flow_ref: str | None = None
    error_reason: str | None = None
    gap_reason: str | None = None
    paused_reason: str | None = None
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)
    started_at: str | None = None
    completed_at: str | None = None

    def __post_init__(self) -> None:
        if self.state in {TaskStepState.EXECUTING, TaskStepState.COMPLETED} and self.broker_result is None:
            raise StateTransitionError(f"{self.state.value} step requires a broker result record.")
        if (
            self.state == TaskStepState.COMPLETED
            and self.broker_result is not None
            and self.broker_result.status != ActionStatus.SUCCESS
        ):
            raise StateTransitionError("COMPLETED step requires a successful broker result record.")

    @property
    def broker_result_ref(self) -> str | None:
        return self.broker_result.action_id if self.broker_result else None

    def to_dict(self) -> dict[str, Any]:
        return {
            "step_id": self.step_id,
            "order": self.order,
            "description": self.description,
            "capability_id": self.capability_id,
            "state": self.state.value,
            "risk": self.risk.value,
            "requires_confirmation": self.requires_confirmation,
            "tool_name": self.tool_name,
            "inputs": self.inputs,
            "outputs": self.outputs,
            "broker_result_ref": self.broker_result_ref,
            "broker_result": self.broker_result.to_dict() if self.broker_result else None,
            "confirmation_flow_ref": self.confirmation_flow_ref,
            "error_reason": self.error_reason,
            "gap_reason": self.gap_reason,
            "paused_reason": self.paused_reason,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
        }


@dataclass
class TaskRecord:
    goal: str
    steps: list[StepRecord]
    task_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    plan_id: str | None = None
    job_id: str | None = None
    state: TaskState = TaskState.PENDING
    paused_reason: str | None = None
    error_reason: str | None = None
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)
    started_at: str | None = None
    completed_at: str | None = None

    def __post_init__(self) -> None:
        if self.state == TaskState.COMPLETED and (
            not self.steps or any(step.state != TaskStepState.COMPLETED for step in self.steps)
        ):
            raise StateTransitionError("COMPLETED task requires completed steps.")

    @property
    def total_steps(self) -> int:
        return len(self.steps)

    @property
    def completed_steps(self) -> int:
        return sum(
            1
            for step in self.steps
            if step.state == TaskStepState.COMPLETED
            and step.broker_result is not None
            and step.broker_result.status == ActionStatus.SUCCESS
        )

    @property
    def progress_percent(self) -> int:
        if not self.steps:
            return 0
        return int((self.completed_steps * 100) / self.total_steps)

    @property
    def current_step_id(self) -> str | None:
        for step in self.steps:
            if step.state != TaskStepState.COMPLETED:
                return step.step_id
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "plan_id": self.plan_id,
            "job_id": self.job_id,
            "goal": self.goal,
            "state": self.state.value,
            "paused_reason": self.paused_reason,
            "error_reason": self.error_reason,
            "total_steps": self.total_steps,
            "completed_steps": self.completed_steps,
            "progress_percent": self.progress_percent,
            "current_step_id": self.current_step_id,
            "steps": [step.to_dict() for step in self.steps],
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
        }


_TASK_TRANSITIONS: dict[TaskState, set[TaskState]] = {
    TaskState.PENDING: {
        TaskState.RUNNING,
        TaskState.PAUSED_CAPABILITY_GAP,
        TaskState.FAILED,
        TaskState.CANCELLED,
    },
    TaskState.RUNNING: {
        TaskState.PAUSED_CONFIRMATION,
        TaskState.PAUSED_CAPABILITY_GAP,
        TaskState.COMPLETED,
        TaskState.FAILED,
        TaskState.CANCELLED,
    },
    TaskState.PAUSED_CONFIRMATION: {
        TaskState.RUNNING,
        TaskState.FAILED,
        TaskState.CANCELLED,
    },
    TaskState.PAUSED_CAPABILITY_GAP: {
        TaskState.RUNNING,
        TaskState.FAILED,
        TaskState.CANCELLED,
    },
    TaskState.COMPLETED: set(),
    TaskState.FAILED: set(),
    TaskState.CANCELLED: set(),
}

_STEP_TRANSITIONS: dict[TaskStepState, set[TaskStepState]] = {
    TaskStepState.PENDING: {
        TaskStepState.READY,
        TaskStepState.BLOCKED_CAPABILITY_GAP,
        TaskStepState.CANCELLED,
    },
    TaskStepState.READY: {
        TaskStepState.EXECUTING,
        TaskStepState.WAITING_CONFIRMATION,
        TaskStepState.BLOCKED_CAPABILITY_GAP,
        TaskStepState.CANCELLED,
    },
    TaskStepState.EXECUTING: {
        TaskStepState.COMPLETED,
        TaskStepState.WAITING_CONFIRMATION,
        TaskStepState.BLOCKED_CAPABILITY_GAP,
        TaskStepState.FAILED,
        TaskStepState.CANCELLED,
    },
    TaskStepState.WAITING_CONFIRMATION: {
        TaskStepState.EXECUTING,
        TaskStepState.FAILED,
        TaskStepState.CANCELLED,
    },
    TaskStepState.BLOCKED_CAPABILITY_GAP: {
        TaskStepState.PENDING,
        TaskStepState.CANCELLED,
    },
    TaskStepState.COMPLETED: set(),
    TaskStepState.FAILED: set(),
    TaskStepState.CANCELLED: set(),
}


class StateTransitionValidator:
    """The only supported mutator for task and step execution states."""

    @staticmethod
    def transition_task(
        task: TaskRecord,
        target: TaskState,
        *,
        paused_reason: str | None = None,
        error_reason: str | None = None,
    ) -> TaskRecord:
        if target not in _TASK_TRANSITIONS[task.state]:
            raise StateTransitionError(f"Illegal task transition: {task.state.value} -> {target.value}")
        if target == TaskState.COMPLETED and (
            not task.steps or any(step.state != TaskStepState.COMPLETED for step in task.steps)
        ):
            raise StateTransitionError("Task cannot complete until every step is completed.")

        now = utc_now()
        task.state = target
        task.updated_at = now
        task.paused_reason = paused_reason if target in {
            TaskState.PAUSED_CONFIRMATION,
            TaskState.PAUSED_CAPABILITY_GAP,
        } else None
        task.error_reason = error_reason if target == TaskState.FAILED else task.error_reason
        if target == TaskState.RUNNING and task.started_at is None:
            task.started_at = now
        if target in {TaskState.COMPLETED, TaskState.FAILED, TaskState.CANCELLED}:
            task.completed_at = now
        return task

    @staticmethod
    def transition_step(
        step: StepRecord,
        target: TaskStepState,
        *,
        broker_result: BrokerResultRecord | None = None,
        confirmation_flow_ref: str | None = None,
        gap_reason: str | None = None,
        paused_reason: str | None = None,
        error_reason: str | None = None,
    ) -> StepRecord:
        if target not in _STEP_TRANSITIONS[step.state]:
            raise StateTransitionError(f"Illegal step transition: {step.state.value} -> {target.value}")

        if target == TaskStepState.EXECUTING:
            if broker_result is None:
                raise StateTransitionError("EXECUTING requires a real broker result record.")
            if step.state == TaskStepState.WAITING_CONFIRMATION and not confirmation_flow_ref:
                raise StateTransitionError(
                    "Confirmation-paused step requires a pending-action flow reference."
                )
            if step.tool_name and broker_result.tool_name != step.tool_name:
                raise StateTransitionError("Broker result tool_name does not match the step tool.")
            step.broker_result = broker_result
            step.outputs = dict(broker_result.data)
            if confirmation_flow_ref:
                step.confirmation_flow_ref = confirmation_flow_ref

        if target == TaskStepState.COMPLETED:
            if step.broker_result is None or step.broker_result.status != ActionStatus.SUCCESS:
                raise StateTransitionError("COMPLETED requires a successful broker result record.")

        now = utc_now()
        step.state = target
        step.updated_at = now
        if target == TaskStepState.EXECUTING and step.started_at is None:
            step.started_at = now
        step.gap_reason = gap_reason if target == TaskStepState.BLOCKED_CAPABILITY_GAP else None
        step.paused_reason = paused_reason if target == TaskStepState.WAITING_CONFIRMATION else None
        step.error_reason = error_reason if target == TaskStepState.FAILED else step.error_reason
        if target in {TaskStepState.COMPLETED, TaskStepState.FAILED, TaskStepState.CANCELLED}:
            step.completed_at = now
        return step
