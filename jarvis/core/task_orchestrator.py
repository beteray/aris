"""Minimal ordered multi-step orchestration through Capability Registry and ActionBroker."""
from __future__ import annotations

import threading
import uuid
from typing import Any

from jarvis.backend.action_types import ActionResult, ActionStatus
from jarvis.backend.permissions import RiskLevel
from jarvis.core.result import CoreStatus
from jarvis.core.task_state import (
    BrokerResultRecord,
    StateTransitionError,
    StateTransitionValidator,
    StepRecord,
    TaskRecord,
    TaskState,
    TaskStepState,
)
from jarvis.core.universal_task import TaskPlan


class TaskOrchestrator:
    """Executes safe ordered steps and honestly pauses at confirmation or capability gaps."""

    def __init__(self, registry: Any, broker: Any | None) -> None:
        self._registry = registry
        self._broker = broker
        self._tasks: dict[str, TaskRecord] = {}
        self._lock = threading.RLock()

    def submit_plan(
        self,
        plan: TaskPlan,
        *,
        goal: str,
        task_id: str | None = None,
        job_id: str | None = None,
    ) -> TaskRecord:
        steps = [
            StepRecord(
                step_id=step.step_id,
                order=index,
                description=step.description,
                capability_id=step.capability_id,
                inputs=dict(step.params),
                risk=step.risk,
                requires_confirmation=step.requires_confirmation,
            )
            for index, step in enumerate(plan.steps)
        ]
        task = TaskRecord(
            task_id=task_id or str(uuid.uuid4()),
            plan_id=plan.plan_id,
            job_id=job_id,
            goal=goal,
            steps=steps,
        )
        with self._lock:
            if task.task_id in self._tasks:
                raise StateTransitionError(f"Task already exists: {task.task_id}")
            self._tasks[task.task_id] = task
            if not task.steps:
                StateTransitionValidator.transition_task(
                    task,
                    TaskState.FAILED,
                    error_reason="EMPTY_PLAN",
                )
                return task
            StateTransitionValidator.transition_task(task, TaskState.RUNNING)
            return self._run(task)

    def get_task(self, task_id: str) -> TaskRecord | None:
        with self._lock:
            return self._tasks.get(task_id)

    def list_tasks(self) -> list[TaskRecord]:
        with self._lock:
            return list(self._tasks.values())

    def resume_capability_gap(self, task_id: str) -> TaskRecord:
        with self._lock:
            task = self._require_task(task_id)
            if task.state != TaskState.PAUSED_CAPABILITY_GAP:
                raise StateTransitionError("Only a capability-gap-paused task can be resumed this way.")
            step = self._current_step(task)
            if step is None or step.state != TaskStepState.BLOCKED_CAPABILITY_GAP:
                raise StateTransitionError("Capability-gap task has no blocked current step.")
            StateTransitionValidator.transition_step(step, TaskStepState.PENDING)
            StateTransitionValidator.transition_task(task, TaskState.RUNNING)
            return self._run(task)

    def resume_after_confirmation(
        self,
        task_id: str,
        result: ActionResult,
        pending_action_id: str,
    ) -> TaskRecord:
        """Continue only from a result supplied by the dedicated confirmation flow."""
        with self._lock:
            task = self._require_task(task_id)
            if task.state != TaskState.PAUSED_CONFIRMATION:
                raise StateTransitionError("Only a confirmation-paused task can resume from confirmation.")
            step = self._current_step(task)
            if step is None or step.state != TaskStepState.WAITING_CONFIRMATION:
                raise StateTransitionError("Confirmation-paused task has no waiting current step.")
            if not pending_action_id:
                raise StateTransitionError("Confirmation resume requires a pending-action flow reference.")
            broker_result = BrokerResultRecord.from_action_result(result)
            StateTransitionValidator.transition_task(task, TaskState.RUNNING)
            StateTransitionValidator.transition_step(
                step,
                TaskStepState.EXECUTING,
                broker_result=broker_result,
                confirmation_flow_ref=pending_action_id,
            )
            self._classify_broker_result(task, step)
            return self._run(task) if task.state == TaskState.RUNNING else task

    def _run(self, task: TaskRecord) -> TaskRecord:
        while task.state == TaskState.RUNNING:
            step = self._current_step(task)
            if step is None:
                StateTransitionValidator.transition_task(task, TaskState.COMPLETED)
                return task
            if step.state != TaskStepState.PENDING:
                raise StateTransitionError(
                    f"Current ordered step must be PENDING, got {step.state.value}."
                )
            self._prepare_and_execute(task, step)
        return task

    def _prepare_and_execute(self, task: TaskRecord, step: StepRecord) -> None:
        if not step.capability_id:
            self._pause_gap(task, step, "UNSUPPORTED")
            return

        capability = self._registry.get(step.capability_id)
        if capability is None:
            self._pause_gap(task, step, "UNSUPPORTED")
            return

        step.risk = capability.risk
        step.requires_confirmation = capability.requires_confirmation
        step.tool_name = capability.tool_name
        status = capability.status
        if status != CoreStatus.OK:
            reason = {
                CoreStatus.NOT_CONFIGURED: "NOT_CONFIGURED",
                CoreStatus.UNSUPPORTED: "UNSUPPORTED",
                CoreStatus.NEEDS_CONFIRMATION: "NEEDS_CONFIRMATION",
                CoreStatus.PARTIAL: "PARTIAL",
                CoreStatus.FAILED: "CAPABILITY_FAILED",
                CoreStatus.CANCELLED: "CAPABILITY_CANCELLED",
            }.get(status, "UNKNOWN")
            if status == CoreStatus.NEEDS_CONFIRMATION:
                StateTransitionValidator.transition_step(step, TaskStepState.READY)
                self._pause_confirmation(task, step, reason)
            elif status == CoreStatus.CANCELLED:
                StateTransitionValidator.transition_step(step, TaskStepState.CANCELLED)
                StateTransitionValidator.transition_task(task, TaskState.CANCELLED)
            else:
                self._pause_gap(task, step, reason)
            return

        if not capability.tool_name:
            self._pause_gap(task, step, "UNSUPPORTED")
            return

        StateTransitionValidator.transition_step(step, TaskStepState.READY)
        if capability.risk != RiskLevel.READ_ONLY or capability.requires_confirmation:
            self._pause_confirmation(task, step, "DEDICATED_CONFIRMATION_FLOW_REQUIRED")
            return
        if self._broker is None:
            self._pause_gap(task, step, "ACTION_BROKER_NOT_CONNECTED")
            return

        try:
            action_result = self._broker.execute(
                tool_name=capability.tool_name,
                args=step.inputs,
                original_command=f"aris task {task.task_id} step {step.step_id}",
                confirmed=False,
            )
        except Exception as exc:
            StateTransitionValidator.transition_task(
                task,
                TaskState.FAILED,
                error_reason=f"ACTION_BROKER_EXCEPTION: {exc}",
            )
            return

        broker_result = BrokerResultRecord.from_action_result(action_result)
        StateTransitionValidator.transition_step(
            step,
            TaskStepState.EXECUTING,
            broker_result=broker_result,
        )
        self._classify_broker_result(task, step)

    def _classify_broker_result(self, task: TaskRecord, step: StepRecord) -> None:
        result = step.broker_result
        if result is None:
            raise StateTransitionError("Cannot classify a step without a broker result.")
        if result.status == ActionStatus.SUCCESS:
            StateTransitionValidator.transition_step(step, TaskStepState.COMPLETED)
            return
        if result.status == ActionStatus.NEEDS_CONFIRMATION:
            self._pause_confirmation(task, step, result.required_confirmation or "NEEDS_CONFIRMATION")
            return
        if result.status in {ActionStatus.NOT_CONFIGURED, ActionStatus.NOT_FOUND}:
            reason = "NOT_CONFIGURED" if result.status == ActionStatus.NOT_CONFIGURED else "UNSUPPORTED"
            self._pause_gap(task, step, reason)
            return
        if result.status == ActionStatus.STOPPED:
            StateTransitionValidator.transition_step(step, TaskStepState.CANCELLED)
            StateTransitionValidator.transition_task(task, TaskState.CANCELLED)
            return
        StateTransitionValidator.transition_step(
            step,
            TaskStepState.FAILED,
            error_reason=result.message,
        )
        StateTransitionValidator.transition_task(
            task,
            TaskState.FAILED,
            error_reason=result.message,
        )

    def _pause_confirmation(self, task: TaskRecord, step: StepRecord, reason: str) -> None:
        StateTransitionValidator.transition_step(
            step,
            TaskStepState.WAITING_CONFIRMATION,
            paused_reason=reason,
        )
        StateTransitionValidator.transition_task(
            task,
            TaskState.PAUSED_CONFIRMATION,
            paused_reason=reason,
        )

    def _pause_gap(self, task: TaskRecord, step: StepRecord, reason: str) -> None:
        StateTransitionValidator.transition_step(
            step,
            TaskStepState.BLOCKED_CAPABILITY_GAP,
            gap_reason=reason,
        )
        StateTransitionValidator.transition_task(
            task,
            TaskState.PAUSED_CAPABILITY_GAP,
            paused_reason=reason,
        )

    def _require_task(self, task_id: str) -> TaskRecord:
        task = self._tasks.get(task_id)
        if task is None:
            raise KeyError(f"Unknown task: {task_id}")
        return task

    @staticmethod
    def _current_step(task: TaskRecord) -> StepRecord | None:
        for step in task.steps:
            if step.state != TaskStepState.COMPLETED:
                return step
        return None
