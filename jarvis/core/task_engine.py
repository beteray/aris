"""Universal Task Engine planning and honest ordered execution."""
from __future__ import annotations

import logging
from typing import Any, TYPE_CHECKING

from jarvis.core.capability_matcher import CapabilityMatcher
from jarvis.core.task_orchestrator import TaskOrchestrator
from jarvis.core.task_planner import TaskPlanner
from jarvis.core.task_state import TaskRecord, TaskState
from jarvis.core.universal_task import (
    MissingCapabilityRequest,
    StepStatus,
    TaskPlan,
    TaskStatus,
    UniversalTask,
)

if TYPE_CHECKING:
    from jarvis.backend.action_broker import ActionBroker
    from jarvis.backend.action_types import ActionResult
    from jarvis.core.capability_registry import CapabilityRegistry
    from jarvis.core.job_store import JobStore

logger = logging.getLogger(__name__)


class TaskEngine:
    """Plans goals and delegates ordered execution to the CORE-5A state machine."""

    def __init__(
        self,
        registry: CapabilityRegistry,
        job_store: JobStore,
        broker: ActionBroker | None = None,
    ) -> None:
        self._registry = registry
        self._job_store = job_store
        self._broker = broker
        self._planner = TaskPlanner()
        self._matcher = CapabilityMatcher(registry)
        self._orchestrator = TaskOrchestrator(registry, broker)

    def submit(self, goal: str, domain: str) -> dict[str, Any]:
        """Plan a goal, then execute every ordered step that can honestly proceed."""
        task = UniversalTask(goal=goal, domain=domain, status=TaskStatus.PLANNING)
        logger.info("[TaskEngine] submit goal=%r domain=%s task_id=%s", goal, domain, task.task_id)
        try:
            plan = self._planner.plan(task)
        except Exception as exc:
            logger.exception("[TaskEngine] planning failed: %s", exc)
            task.status = TaskStatus.FAILED
            task.error = f"Planning error: {exc}"
            return task.to_dict()
        return self._match_and_execute(task, plan)

    def submit_plan(self, goal: str, domain: str, plan: TaskPlan) -> dict[str, Any]:
        """Accept an explicit ordered plan and execute it through CORE-5A."""
        task = UniversalTask(goal=goal, domain=domain, status=TaskStatus.PLANNING, plan=plan)
        return self._match_and_execute(task, plan)

    def plan_only(self, goal: str, domain: str) -> dict[str, Any]:
        """Return a matched plan without creating a job or execution record."""
        task = UniversalTask(goal=goal, domain=domain, status=TaskStatus.PLANNING)
        try:
            plan = self._planner.plan(task)
            plan, missing = self._matcher.match(plan)
        except Exception as exc:
            logger.exception("[TaskEngine] plan_only failed: %s", exc)
            task.status = TaskStatus.FAILED
            task.error = str(exc)
            return task.to_dict()

        task.plan = plan
        task.missing_capabilities = missing
        overall = plan.overall_status
        if overall in (StepStatus.MISSING, StepStatus.BLOCKED):
            task.status = TaskStatus.BLOCKED
        elif overall == StepStatus.PARTIAL:
            task.status = TaskStatus.PARTIAL
        else:
            task.status = TaskStatus.READY
        return task.to_dict()

    def get_task_record(self, task_id: str) -> dict[str, Any] | None:
        record = self._orchestrator.get_task(task_id)
        return record.to_dict() if record else None

    def resume_capability_gap(self, task_id: str) -> dict[str, Any]:
        record = self._orchestrator.resume_capability_gap(task_id)
        self._sync_job(record)
        return record.to_dict()

    def resume_after_confirmation(
        self,
        task_id: str,
        result: ActionResult,
        pending_action_id: str,
    ) -> dict[str, Any]:
        """Resume only with a result produced by the dedicated confirmation flow."""
        record = self._orchestrator.resume_after_confirmation(task_id, result, pending_action_id)
        self._sync_job(record)
        return record.to_dict()

    def missing_summary(self, missing: list[MissingCapabilityRequest]) -> str:
        """Human-readable summary of capability gaps."""
        if not missing:
            return "Wszystkie kroki maja dostepne zdolnosci."
        lines = ["Missing capabilities:"]
        for request in missing:
            contract_note = ""
            if request.build_contract:
                contract = request.build_contract
                contract_note = (
                    f" (possible build plan: {contract.build_type.value}, "
                    f"effort: {contract.estimated_effort})"
                )
            lines.append(f"  - {request.capability_id_needed}: {request.description}{contract_note}")
        return "\n".join(lines)

    def _match_and_execute(self, task: UniversalTask, plan: TaskPlan) -> dict[str, Any]:
        try:
            plan, missing = self._matcher.match(plan)
        except Exception as exc:
            logger.exception("[TaskEngine] matching failed: %s", exc)
            task.status = TaskStatus.FAILED
            task.error = f"Capability matching error: {exc}"
            return task.to_dict()

        task.plan = plan
        task.missing_capabilities = missing
        first_step = plan.steps[0] if plan.steps else None
        first_step_blocked = first_step is None or first_step.step_status in {
            StepStatus.MISSING,
            StepStatus.BLOCKED,
        }
        if not first_step_blocked:
            job = self._job_store.create(
                title=f"[UTE] {task.goal[:80]}",
                command=task.goal,
                source="task_engine",
            )
            task.job_id = job.id

        record = self._orchestrator.submit_plan(
            plan,
            goal=task.goal,
            task_id=task.task_id,
            job_id=task.job_id,
        )
        task.execution = record
        task.status = self._legacy_status(record, without_job=task.job_id is None)
        self._sync_job(record)
        logger.info(
            "[TaskEngine] task %s state=%s completed_steps=%d/%d",
            task.task_id,
            record.state.value,
            record.completed_steps,
            record.total_steps,
        )
        return task.to_dict()

    def _sync_job(self, record: TaskRecord) -> None:
        if not record.job_id:
            return
        if any(step.broker_result is not None for step in record.steps):
            self._job_store.start(record.job_id)
        self._job_store.complete_from_core(record.job_id, self._job_result(record))

    @staticmethod
    def _legacy_status(record: TaskRecord, *, without_job: bool = False) -> TaskStatus:
        if record.state == TaskState.COMPLETED:
            return TaskStatus.DONE
        if record.state == TaskState.PAUSED_CONFIRMATION:
            return TaskStatus.NEEDS_CONFIRMATION
        if record.state == TaskState.PAUSED_CAPABILITY_GAP:
            if without_job:
                return TaskStatus.BLOCKED
            if record.paused_reason == "NOT_CONFIGURED":
                return TaskStatus.NOT_CONFIGURED
            return TaskStatus.UNSUPPORTED
        if record.state == TaskState.CANCELLED:
            return TaskStatus.CANCELLED
        if record.state == TaskState.FAILED:
            return TaskStatus.FAILED
        return TaskStatus.EXECUTING

    @staticmethod
    def _job_result(record: TaskRecord) -> dict[str, Any]:
        status = {
            TaskState.COMPLETED: "OK",
            TaskState.PAUSED_CONFIRMATION: "NEEDS_CONFIRMATION",
            TaskState.PAUSED_CAPABILITY_GAP: (
                "NOT_CONFIGURED" if record.paused_reason == "NOT_CONFIGURED" else "UNSUPPORTED"
            ),
            TaskState.FAILED: "FAILED",
            TaskState.CANCELLED: "CANCELLED",
            TaskState.RUNNING: "PARTIAL",
            TaskState.PENDING: "PARTIAL",
        }[record.state]
        return {
            "status": status,
            "message": (
                f"Task {record.state.value}: "
                f"{record.completed_steps}/{record.total_steps} broker-backed steps completed."
            ),
            "orchestration": record.to_dict(),
        }
