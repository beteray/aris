from __future__ import annotations

from typing import Any

import pytest

from jarvis.backend.action_types import ActionResult, ActionStatus
from jarvis.backend.permissions import RiskLevel
from jarvis.core.capability_registry import Capability, CapabilityRegistry
from jarvis.core.job_store import JobStore
from jarvis.core.jobs import JobStatus
from jarvis.core.result import CoreStatus
from jarvis.core.task_engine import TaskEngine
from jarvis.core.task_orchestrator import TaskOrchestrator
from jarvis.core.task_state import (
    BrokerResultRecord,
    StateTransitionError,
    StateTransitionValidator,
    StepRecord,
    TaskState,
    TaskStepState,
)
from jarvis.core.universal_task import TaskPlan, TaskStep


class RecordingBroker:
    def __init__(self, results: list[ActionResult]) -> None:
        self.results = list(results)
        self.calls: list[dict[str, Any]] = []

    def execute(
        self,
        tool_name: str,
        args: dict[str, Any] | None = None,
        original_command: str = "",
        confirmed: bool = False,
        confirmation_kind: str | None = None,
    ) -> ActionResult:
        self.calls.append(
            {
                "tool_name": tool_name,
                "args": args or {},
                "original_command": original_command,
                "confirmed": confirmed,
                "confirmation_kind": confirmation_kind,
            }
        )
        return self.results.pop(0)


def _result(tool_name: str, status: ActionStatus, action_id: str) -> ActionResult:
    return ActionResult(
        action_id=action_id,
        tool_name=tool_name,
        status=status,
        message=f"{tool_name}: {status.value}",
        data={"evidence": action_id},
    )


def _register(
    registry: CapabilityRegistry,
    capability_id: str,
    tool_name: str,
    *,
    status: CoreStatus = CoreStatus.OK,
    risk: RiskLevel = RiskLevel.READ_ONLY,
    requires_confirmation: bool = False,
) -> None:
    registry.register(
        Capability(
            capability_id=capability_id,
            name=capability_id,
            description=capability_id,
            owner="test",
            command_examples=[],
            status_provider=lambda: status,
            risk=risk,
            requires_confirmation=requires_confirmation,
            tool_name=tool_name,
        )
    )


def _plan(*capability_ids: str) -> TaskPlan:
    return TaskPlan(
        steps=[
            TaskStep(description=f"Run {capability_id}", capability_id=capability_id)
            for capability_id in capability_ids
        ]
    )


def test_state_machine_invariants() -> None:
    with pytest.raises(StateTransitionError):
        StepRecord(
            step_id="fake",
            order=0,
            description="Fake executing",
            capability_id="core.status",
            state=TaskStepState.EXECUTING,
        )

    step = StepRecord(
        step_id="step-1",
        order=0,
        description="Invariant",
        capability_id="core.status",
    )

    with pytest.raises(StateTransitionError):
        StateTransitionValidator.transition_step(step, TaskStepState.COMPLETED)
    with pytest.raises(StateTransitionError):
        StateTransitionValidator.transition_step(step, TaskStepState.EXECUTING)

    StateTransitionValidator.transition_step(step, TaskStepState.READY)
    with pytest.raises(StateTransitionError):
        StateTransitionValidator.transition_step(step, TaskStepState.COMPLETED)


def test_no_fake_multistep_progress() -> None:
    registry = CapabilityRegistry()
    _register(registry, "safe.one", "safe.one")
    _register(registry, "safe.two", "safe.two")
    broker = RecordingBroker(
        [
            _result("safe.one", ActionStatus.SUCCESS, "action-1"),
            _result("safe.two", ActionStatus.ERROR, "action-2"),
        ]
    )

    task = TaskOrchestrator(registry, broker).submit_plan(_plan("safe.one", "safe.two"), goal="two steps")

    assert task.state == TaskState.FAILED
    assert [step.state for step in task.steps] == [TaskStepState.COMPLETED, TaskStepState.FAILED]
    assert task.completed_steps == 1
    assert task.progress_percent == 50
    assert [call["confirmed"] for call in broker.calls] == [False, False]


def test_capability_gap_honest() -> None:
    registry = CapabilityRegistry()
    _register(registry, "safe.one", "safe.one")
    _register(registry, "safe.three", "safe.three")
    broker = RecordingBroker([_result("safe.one", ActionStatus.SUCCESS, "action-1")])

    orchestrator = TaskOrchestrator(registry, broker)
    task = orchestrator.submit_plan(
        _plan("safe.one", "missing.two", "safe.three"),
        goal="pause on gap",
    )

    assert task.state == TaskState.PAUSED_CAPABILITY_GAP
    assert [step.state for step in task.steps] == [
        TaskStepState.COMPLETED,
        TaskStepState.BLOCKED_CAPABILITY_GAP,
        TaskStepState.PENDING,
    ]
    assert task.steps[0].broker_result_ref == "action-1"
    assert task.steps[1].gap_reason == "UNSUPPORTED"
    assert len(broker.calls) == 1

    _register(registry, "missing.two", "missing.two")
    broker.results.extend(
        [
            _result("missing.two", ActionStatus.SUCCESS, "action-2"),
            _result("safe.three", ActionStatus.SUCCESS, "action-3"),
        ]
    )
    task = orchestrator.resume_capability_gap(task.task_id)

    assert task.state == TaskState.COMPLETED
    assert task.completed_steps == 3
    assert task.steps[0].broker_result_ref == "action-1"


def test_confirmation_pause_resume() -> None:
    registry = CapabilityRegistry()
    _register(registry, "safe.one", "safe.one")
    _register(
        registry,
        "risky.two",
        "risky.two",
        risk=RiskLevel.MEDIUM_RISK,
        requires_confirmation=True,
    )
    _register(registry, "safe.three", "safe.three")
    broker = RecordingBroker(
        [
            _result("safe.one", ActionStatus.SUCCESS, "action-1"),
            _result("safe.three", ActionStatus.SUCCESS, "action-3"),
        ]
    )
    orchestrator = TaskOrchestrator(registry, broker)

    task = orchestrator.submit_plan(_plan("safe.one", "risky.two", "safe.three"), goal="confirm middle")

    assert task.state == TaskState.PAUSED_CONFIRMATION
    assert task.steps[1].state == TaskStepState.WAITING_CONFIRMATION
    assert len(broker.calls) == 1

    with pytest.raises(StateTransitionError):
        orchestrator.resume_after_confirmation(
            task.task_id,
            _result("risky.two", ActionStatus.SUCCESS, "unlinked-action-2"),
            "",
        )

    task = orchestrator.resume_after_confirmation(
        task.task_id,
        _result("risky.two", ActionStatus.SUCCESS, "confirmed-action-2"),
        "pending-action-2",
    )

    assert task.state == TaskState.COMPLETED
    assert all(step.state == TaskStepState.COMPLETED for step in task.steps)
    assert task.steps[1].broker_result_ref == "confirmed-action-2"
    assert task.steps[1].confirmation_flow_ref == "pending-action-2"
    assert [call["tool_name"] for call in broker.calls] == ["safe.one", "safe.three"]


def test_step_cannot_complete_without_broker_result() -> None:
    step = StepRecord(
        step_id="step-1",
        order=0,
        description="No evidence",
        capability_id="core.status",
    )
    StateTransitionValidator.transition_step(step, TaskStepState.READY)

    with pytest.raises(StateTransitionError):
        StateTransitionValidator.transition_step(step, TaskStepState.EXECUTING)

    fake_failure = BrokerResultRecord.from_action_result(
        _result("core.status", ActionStatus.ERROR, "failure-result")
    )
    StateTransitionValidator.transition_step(step, TaskStepState.EXECUTING, broker_result=fake_failure)
    with pytest.raises(StateTransitionError):
        StateTransitionValidator.transition_step(step, TaskStepState.COMPLETED)


def test_task_progress_counts_only_real_completed_steps() -> None:
    registry = CapabilityRegistry()
    _register(registry, "safe.one", "safe.one")
    broker = RecordingBroker([_result("safe.one", ActionStatus.SUCCESS, "action-1")])

    task = TaskOrchestrator(registry, broker).submit_plan(
        _plan("safe.one", "missing.two", "missing.three"),
        goal="honest progress",
    )

    assert task.completed_steps == 1
    assert task.total_steps == 3
    assert task.progress_percent == 33
    assert task.steps[0].broker_result is not None
    assert task.steps[1].broker_result is None
    assert task.steps[2].broker_result is None


def test_task_engine_executes_an_explicit_multistep_plan() -> None:
    registry = CapabilityRegistry()
    _register(registry, "safe.one", "safe.one")
    _register(registry, "safe.two", "safe.two")
    broker = RecordingBroker(
        [
            _result("safe.one", ActionStatus.SUCCESS, "action-1"),
            _result("safe.two", ActionStatus.SUCCESS, "action-2"),
        ]
    )
    jobs = JobStore()

    result = TaskEngine(registry, jobs, broker).submit_plan(
        "explicit safe plan",
        "test",
        _plan("safe.one", "safe.two"),
    )

    assert result["status"] == "DONE"
    assert result["execution"]["state"] == "COMPLETED"
    assert result["execution"]["completed_steps"] == 2
    assert jobs.get(result["job_id"]).status == JobStatus.COMPLETED
