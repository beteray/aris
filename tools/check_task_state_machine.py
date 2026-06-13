"""CORE-5A honest task state machine checker."""
from __future__ import annotations

import inspect
import sys
import traceback
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from jarvis.backend.action_types import ActionResult, ActionStatus
from jarvis.backend.permissions import RiskLevel
from jarvis.core.capability_registry import Capability, CapabilityRegistry
from jarvis.core.result import CoreStatus
from jarvis.core.task_orchestrator import TaskOrchestrator
from jarvis.core.task_state import (
    StateTransitionError,
    StateTransitionValidator,
    StepRecord,
    TaskState,
    TaskStepState,
)
from jarvis.core.tool_builder import ToolBuilder
from jarvis.core.universal_task import TaskPlan, TaskStep


PASS = "\033[92m[PASS]\033[0m"
FAIL = "\033[91m[FAIL]\033[0m"
INFO = "\033[94m[INFO]\033[0m"
_failures: list[str] = []


def check(label: str, fn: Any) -> None:
    try:
        fn()
        print(f"{PASS} {label}")
    except Exception:
        print(f"{FAIL} {label}")
        traceback.print_exc()
        _failures.append(label)


class RecordingBroker:
    def __init__(self, results: list[ActionResult]) -> None:
        self.results = list(results)
        self.calls: list[str] = []

    def execute(
        self,
        tool_name: str,
        args: dict[str, Any] | None = None,
        original_command: str = "",
        confirmed: bool = False,
        confirmation_kind: str | None = None,
    ) -> ActionResult:
        assert confirmed is False
        self.calls.append(tool_name)
        return self.results.pop(0)


def _register(registry: CapabilityRegistry, capability_id: str, tool_name: str) -> None:
    registry.register(
        Capability(
            capability_id=capability_id,
            name=capability_id,
            description=capability_id,
            owner="checker",
            command_examples=[],
            status_provider=lambda: CoreStatus.OK,
            risk=RiskLevel.READ_ONLY,
            requires_confirmation=False,
            tool_name=tool_name,
        )
    )


def _result(tool_name: str, action_id: str) -> ActionResult:
    return ActionResult(
        action_id=action_id,
        tool_name=tool_name,
        status=ActionStatus.SUCCESS,
        message="Broker-backed success.",
    )


def check_required_files() -> None:
    required = [
        "docs/TASK_STATE_MACHINE.md",
        "jarvis/core/task_state.py",
        "jarvis/core/task_orchestrator.py",
        "tests/test_task_state_machine.py",
    ]
    missing = [path for path in required if not (PROJECT_ROOT / path).exists()]
    assert not missing, f"Missing files: {missing}"


def check_illegal_transitions() -> None:
    step = StepRecord("step", 0, "guard", "safe.one")
    try:
        StateTransitionValidator.transition_step(step, TaskStepState.COMPLETED)
    except StateTransitionError:
        return
    raise AssertionError("Illegal PENDING -> COMPLETED transition was accepted.")


def check_no_fake_executing_or_completed() -> None:
    try:
        StepRecord("fake", 0, "fake", "safe.one", state=TaskStepState.EXECUTING)
    except StateTransitionError:
        pass
    else:
        raise AssertionError("Fake EXECUTING StepRecord construction was accepted.")
    for target in (TaskStepState.EXECUTING, TaskStepState.COMPLETED):
        step = StepRecord("step", 0, "guard", "safe.one")
        try:
            StateTransitionValidator.transition_step(step, target)
        except StateTransitionError:
            continue
        raise AssertionError(f"Unevidenced {target.value} transition was accepted.")


def check_ordered_broker_path() -> None:
    registry = CapabilityRegistry()
    _register(registry, "safe.one", "safe.one")
    _register(registry, "safe.two", "safe.two")
    broker = RecordingBroker([_result("safe.one", "one"), _result("safe.two", "two")])
    plan = TaskPlan(
        steps=[
            TaskStep(description="one", capability_id="safe.one"),
            TaskStep(description="two", capability_id="safe.two"),
        ]
    )
    task = TaskOrchestrator(registry, broker).submit_plan(plan, goal="ordered")
    assert task.state == TaskState.COMPLETED
    assert task.completed_steps == 2
    assert broker.calls == ["safe.one", "safe.two"]
    assert all(step.broker_result_ref for step in task.steps)


def check_gap_is_honest() -> None:
    registry = CapabilityRegistry()
    _register(registry, "safe.one", "safe.one")
    broker = RecordingBroker([_result("safe.one", "one")])
    plan = TaskPlan(
        steps=[
            TaskStep(description="one", capability_id="safe.one"),
            TaskStep(description="missing", capability_id="missing.two"),
        ]
    )
    task = TaskOrchestrator(registry, broker).submit_plan(plan, goal="gap")
    assert task.state == TaskState.PAUSED_CAPABILITY_GAP
    assert task.completed_steps == 1
    assert task.steps[1].state == TaskStepState.BLOCKED_CAPABILITY_GAP


def check_static_safety_paths() -> None:
    orchestrator_source = inspect.getsource(TaskOrchestrator)
    tool_builder_source = inspect.getsource(ToolBuilder)
    assert "_registry.get" in orchestrator_source
    assert "_broker.execute" in orchestrator_source
    assert "pending_action_id" in orchestrator_source
    assert "confirmed=True" not in orchestrator_source
    assert "confirmed = True" not in orchestrator_source
    assert not hasattr(ToolBuilder, "execute")
    assert "subprocess" not in tool_builder_source


def main() -> int:
    print(f"\n{INFO} === CORE-5A: Honest Task State Machine Checker ===\n")
    check("Required spec, models, orchestrator, and tests exist", check_required_files)
    check("Illegal transitions are rejected", check_illegal_transitions)
    check("EXECUTING and COMPLETED require broker evidence", check_no_fake_executing_or_completed)
    check("Ordered safe steps execute through ActionBroker", check_ordered_broker_path)
    check("Capability gaps pause without losing completed evidence", check_gap_is_honest)
    check("Tool Builder stays plan-only and no inline confirmation shortcut exists", check_static_safety_paths)
    print()
    if _failures:
        print(f"{FAIL} {len(_failures)} CORE-5A check(s) failed.")
        return 1
    print(f"{PASS} All CORE-5A honest task state machine checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
