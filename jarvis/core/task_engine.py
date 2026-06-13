"""
jarvis.core.task_engine
~~~~~~~~~~~~~~~~~~~~~~~
Universal Task Engine (UTE) — CORE-4A orchestrator.

Wires together:
  TaskPlanner → CapabilityMatcher → JobStore

Flow:
  1. Receive user goal + domain (from AgentBrain / IntentFrame).
  2. Create UniversalTask.
  3. TaskPlanner → TaskPlan (conservative, all steps start MISSING).
  4. CapabilityMatcher → resolves step statuses, collects gaps.
  5. If BLOCKED → return task dict with missing_capabilities for frontend.
  6. If READY / PARTIAL → create Job in JobStore for live feed tracking.

Rules:
  - Never bypasses ActionBroker or confirmation flows.
  - Never fakes capabilities.
  - Never sets confirmed=True.
  - PARTIAL plans are submitted but partial steps are noted in job result.
"""
from __future__ import annotations

import logging
from typing import Any, TYPE_CHECKING

from jarvis.backend.permissions import RiskLevel
from jarvis.core.result import CoreStatus
from jarvis.core.capability_matcher import CapabilityMatcher
from jarvis.core.task_planner import TaskPlanner
from jarvis.core.universal_task import (
    MissingCapabilityRequest,
    StepStatus,
    TaskStatus,
    UniversalTask,
)

if TYPE_CHECKING:
    from jarvis.backend.action_broker import ActionBroker
    from jarvis.core.capability_registry import CapabilityRegistry
    from jarvis.core.job_store import JobStore

logger = logging.getLogger(__name__)


class TaskEngine:
    """
    Main orchestrator for CORE-4A.

    Instantiated once; shared across requests (thread-safe per JobStore).
    """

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

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def submit(self, goal: str, domain: str) -> dict[str, Any]:
        """
        Accept a user goal and orchestrate planning + capability matching.

        Returns a serializable dict representing the UniversalTask state.
        The caller must NOT pass confirmed=True; confirmation is handled
        by ActionBroker when the job executes a high-risk step.
        """
        task = UniversalTask(goal=goal, domain=domain)
        task.status = TaskStatus.PLANNING
        logger.info("[TaskEngine] submit goal=%r domain=%s task_id=%s", goal, domain, task.task_id)

        # --- Plan ---
        try:
            plan = self._planner.plan(task)
        except Exception as exc:
            logger.exception("[TaskEngine] planning failed: %s", exc)
            task.status = TaskStatus.FAILED
            task.error = f"Planning error: {exc}"
            return task.to_dict()

        task.plan = plan

        # --- Match capabilities ---
        try:
            plan, missing = self._matcher.match(plan)
        except Exception as exc:
            logger.exception("[TaskEngine] matching failed: %s", exc)
            task.status = TaskStatus.FAILED
            task.error = f"Capability matching error: {exc}"
            return task.to_dict()

        task.missing_capabilities = missing
        overall = plan.overall_status

        # --- Decide outcome ---
        if overall in (StepStatus.MISSING, StepStatus.BLOCKED):
            task.status = TaskStatus.BLOCKED
            logger.warning(
                "[TaskEngine] task BLOCKED — %d missing capability(ies)", len(missing)
            )
            return task.to_dict()

        # READY or PARTIAL — submit to JobSystem
        task.status = TaskStatus.PARTIAL if overall == StepStatus.PARTIAL else TaskStatus.READY

        job_title = f"[UTE] {goal[:80]}"
        job = self._job_store.create(title=job_title, command=goal, source="task_engine")
        task.job_id = job.id

        first_step = plan.steps[0] if plan.steps else None
        if not first_step:
            self._job_store.start(job.id)
            self._job_store.complete_from_core(job.id, {"status": "OK", "message": "Plan is empty, nothing to execute."})
            task.status = TaskStatus.DONE
        else:
            capability_id = first_step.capability_id
            if capability_id is None:
                self._job_store.start(job.id)
                self._job_store.complete_from_core(job.id, {"status": "OK", "message": f"Reasoning step: {first_step.description}"})
                task.status = TaskStatus.DONE
            else:
                capability = self._registry.get(capability_id)
                if capability is None:
                    self._job_store.complete_from_core(job.id, {"status": "UNSUPPORTED", "message": f"Capability not found: {capability_id}"})
                    task.status = TaskStatus.UNSUPPORTED
                else:
                    cap_status = capability.status
                    if cap_status == CoreStatus.NOT_CONFIGURED:
                        self._job_store.complete_from_core(job.id, {"status": "NOT_CONFIGURED", "message": f"Capability requires configuration: {capability_id}"})
                        task.status = TaskStatus.NOT_CONFIGURED
                    elif cap_status == CoreStatus.UNSUPPORTED:
                        self._job_store.complete_from_core(job.id, {"status": "UNSUPPORTED", "message": f"Capability is unsupported: {capability_id}"})
                        task.status = TaskStatus.UNSUPPORTED
                    elif cap_status == CoreStatus.NEEDS_CONFIRMATION:
                        self._job_store.complete_from_core(job.id, {"status": "NEEDS_CONFIRMATION", "message": f"Capability requires confirmation: {capability_id}"})
                        task.status = TaskStatus.NEEDS_CONFIRMATION
                    elif cap_status == CoreStatus.FAILED:
                        self._job_store.complete_from_core(job.id, {"status": "FAILED", "message": f"Capability is in FAILED state: {capability_id}"})
                        task.status = TaskStatus.FAILED
                    elif cap_status == CoreStatus.CANCELLED:
                        self._job_store.complete_from_core(job.id, {"status": "CANCELLED", "message": f"Capability cancelled: {capability_id}"})
                        task.status = TaskStatus.CANCELLED
                    elif cap_status == CoreStatus.OK:
                        if capability.tool_name is None:
                            self._job_store.complete_from_core(job.id, {"status": "UNSUPPORTED", "message": f"Capability has no executable handler: {capability_id}"})
                            task.status = TaskStatus.UNSUPPORTED
                        else:
                            is_safe_read_only = (capability.risk == RiskLevel.READ_ONLY) and (not capability.requires_confirmation)
                            if not is_safe_read_only:
                                self._job_store.complete_from_core(job.id, {"status": "NEEDS_CONFIRMATION", "message": f"Capability requires confirmation (not safe/read-only): {capability_id}"})
                                task.status = TaskStatus.NEEDS_CONFIRMATION
                            else:
                                if self._broker is None:
                                    self._job_store.complete_from_core(job.id, {"status": "FAILED", "message": "ActionBroker not available for execution."})
                                    task.status = TaskStatus.FAILED
                                else:
                                    self._job_store.start(job.id)
                                    try:
                                        action_result = self._broker.execute(
                                            tool_name=capability.tool_name,
                                            args=first_step.params,
                                            original_command=f"aris core capability {capability_id}",
                                            confirmed=False,
                                        )
                                        result_dict = action_result.to_dict()
                                        self._job_store.complete_from_core(job.id, result_dict)

                                        from jarvis.backend.action_types import ActionStatus
                                        if action_result.status == ActionStatus.SUCCESS:
                                            task.status = TaskStatus.DONE
                                        elif action_result.status == ActionStatus.NEEDS_CONFIRMATION:
                                            task.status = TaskStatus.NEEDS_CONFIRMATION
                                        elif action_result.status == ActionStatus.PARTIAL:
                                            task.status = TaskStatus.PARTIAL
                                        elif action_result.status == ActionStatus.NOT_CONFIGURED:
                                            task.status = TaskStatus.NOT_CONFIGURED
                                        elif action_result.status == ActionStatus.NOT_FOUND:
                                            task.status = TaskStatus.UNSUPPORTED
                                        elif action_result.status == ActionStatus.STOPPED:
                                            task.status = TaskStatus.CANCELLED
                                        else:
                                            task.status = TaskStatus.FAILED
                                    except Exception as exc:
                                        self._job_store.complete_from_core(job.id, {"status": "FAILED", "message": f"Execution failed: {exc}"})
                                        task.status = TaskStatus.FAILED
                    else:
                        self._job_store.complete_from_core(job.id, {"status": "FAILED", "message": f"Unknown capability status: {cap_status}"})
                        task.status = TaskStatus.FAILED

        logger.info(
            "[TaskEngine] task %s submitted as job %s (plan_status=%s, final_task_status=%s)",
            task.task_id, job.id, overall.value, task.status.value,
        )
        return task.to_dict()

    def plan_only(self, goal: str, domain: str) -> dict[str, Any]:
        """
        Return a planned + matched task without submitting to JobStore.

        Use this for previewing what A.R.I.S. would do before executing.
        """
        task = UniversalTask(goal=goal, domain=domain)
        task.status = TaskStatus.PLANNING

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

    def missing_summary(self, missing: list[MissingCapabilityRequest]) -> str:
        """Human-readable summary of capability gaps."""
        if not missing:
            return "Wszystkie kroki mają dostępne zdolności."
        lines = ["Brakujące zdolności:"]
        for req in missing:
            contract_note = ""
            if req.build_contract:
                bc = req.build_contract
                contract_note = (
                    f" (możliwe do zbudowania: {bc.build_type.value}, "
                    f"wysiłek: {bc.estimated_effort})"
                )
            lines.append(f"  • {req.capability_id_needed}: {req.description}{contract_note}")
        return "\n".join(lines)
