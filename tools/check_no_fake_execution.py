"""
tools/check_no_fake_execution.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
CORE-4C: Safe execution smoke checker.
Verifies that TaskEngine does not bypass ActionBroker or fake task execution.
"""
from __future__ import annotations

import sys
import traceback
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from jarvis.backend.permissions import RiskLevel
from jarvis.core.capability_registry import Capability, CapabilityRegistry
from jarvis.core.job_store import JobStore
from jarvis.core.jobs import JobStatus
from jarvis.core.result import CoreStatus
from jarvis.core.task_engine import TaskEngine
from jarvis.core.universal_task import TaskStatus, StepStatus
from jarvis.backend.action_types import ActionResult, ActionStatus

PASS = "\033[92m[PASS]\033[0m"
FAIL = "\033[91m[FAIL]\033[0m"
INFO = "\033[94m[INFO]\033[0m"

_failures: list[str] = []


def check(label: str, fn: Any) -> Any:
    try:
        result = fn()
        print(f"{PASS} {label}")
        return result
    except Exception as exc:
        print(f"{FAIL} {label}")
        traceback.print_exc()
        _failures.append(label)
        return None


class MockActionBroker:
    def __init__(self, execute_result: ActionResult) -> None:
        self.execute_result = execute_result
        self.calls: list[dict[str, Any]] = []

    def execute(
        self,
        tool_name: str,
        args: dict[str, Any] | None = None,
        original_command: str = "",
        confirmed: bool = False,
        confirmation_kind: str | None = None,
    ) -> ActionResult:
        self.calls.append({
            "tool_name": tool_name,
            "args": args,
            "original_command": original_command,
            "confirmed": confirmed,
        })
        return self.execute_result


def _register_brain_plan(registry: CapabilityRegistry) -> None:
    registry.register(Capability(
        capability_id="brain.plan",
        name="Brain Plan",
        description="Brain Plan",
        owner="test",
        command_examples=[],
        status_provider=lambda: CoreStatus.OK,
        risk=RiskLevel.READ_ONLY,
        requires_confirmation=False,
    ))


def test_unregistered_capability():
    # Setup registry with no capabilities
    registry = CapabilityRegistry()
    job_store = JobStore()
    engine = TaskEngine(registry=registry, job_store=job_store)

    # Submit goal
    result = engine.submit(goal="check status", domain="core")

    # For unregistered capabilities, the matcher flags MISSING/BLOCKED
    # Task status must be BLOCKED and NO job should be created.
    assert result["job_id"] is None
    assert result["status"] == "BLOCKED"
    assert len(result["missing_capabilities"]) > 0


def test_unconfigured_capability():
    registry = CapabilityRegistry()
    registry.register(Capability(
        capability_id="core.status",
        name="Status",
        description="System status",
        owner="test",
        command_examples=["status"],
        status_provider=lambda: CoreStatus.NOT_CONFIGURED,
        risk=RiskLevel.READ_ONLY,
        requires_confirmation=False,
    ))
    _register_brain_plan(registry)
    job_store = JobStore()
    engine = TaskEngine(registry=registry, job_store=job_store)

    result = engine.submit(goal="status", domain="core")

    assert result["job_id"] is not None
    job = job_store.get(result["job_id"])
    assert job is not None
    assert job.status == JobStatus.NOT_CONFIGURED
    assert result["status"] == "NOT_CONFIGURED"


def test_risky_capability_needs_confirmation():
    # LOW_RISK capability is not safe/read-only
    registry = CapabilityRegistry()
    registry.register(Capability(
        capability_id="core.status",
        name="Status",
        description="System status",
        owner="test",
        command_examples=["status"],
        status_provider=lambda: CoreStatus.OK,
        risk=RiskLevel.LOW_RISK,
        requires_confirmation=False,
        tool_name="system.status",
    ))
    _register_brain_plan(registry)
    job_store = JobStore()
    engine = TaskEngine(registry=registry, job_store=job_store)

    result = engine.submit(goal="status", domain="core")

    assert result["job_id"] is not None
    job = job_store.get(result["job_id"])
    assert job is not None
    assert job.status == JobStatus.NEEDS_CONFIRMATION
    assert result["status"] == "NEEDS_CONFIRMATION"


def test_no_tool_name_unsupported():
    # Registered capability with status OK but no tool name is unsupported
    registry = CapabilityRegistry()
    registry.register(Capability(
        capability_id="core.status",
        name="Status",
        description="System status",
        owner="test",
        command_examples=["status"],
        status_provider=lambda: CoreStatus.OK,
        risk=RiskLevel.READ_ONLY,
        requires_confirmation=False,
        tool_name=None,
    ))
    _register_brain_plan(registry)
    job_store = JobStore()
    engine = TaskEngine(registry=registry, job_store=job_store)

    result = engine.submit(goal="status", domain="core")

    assert result["job_id"] is not None
    job = job_store.get(result["job_id"])
    assert job is not None
    assert job.status == JobStatus.UNSUPPORTED
    assert result["status"] == "UNSUPPORTED"


def test_safe_read_only_success():
    registry = CapabilityRegistry()
    registry.register(Capability(
        capability_id="core.status",
        name="Status",
        description="System status",
        owner="test",
        command_examples=["status"],
        status_provider=lambda: CoreStatus.OK,
        risk=RiskLevel.READ_ONLY,
        requires_confirmation=False,
        tool_name="system.status",
    ))
    _register_brain_plan(registry)
    job_store = JobStore()

    mock_result = ActionResult(
        action_id="123",
        tool_name="system.status",
        status=ActionStatus.SUCCESS,
        message="Success result",
    )
    broker = MockActionBroker(mock_result)
    engine = TaskEngine(registry=registry, job_store=job_store, broker=broker)

    result = engine.submit(goal="status", domain="core")

    # The first real step succeeds, but the second planned brain.plan step has
    # no executable handler. The multi-step task must pause honestly.
    assert result["job_id"] is not None
    job = job_store.get(result["job_id"])
    assert job is not None
    assert job.status == JobStatus.UNSUPPORTED
    assert result["status"] == "UNSUPPORTED"
    assert len(broker.calls) == 1
    assert broker.calls[0]["tool_name"] == "system.status"
    assert broker.calls[0]["confirmed"] is False  # Must NOT inline confirmed=True
    assert result["execution"]["completed_steps"] == 1
    assert result["execution"]["progress_percent"] == 50
    assert result["execution"]["steps"][1]["gap_reason"] == "UNSUPPORTED"


def test_safe_read_only_failure():
    registry = CapabilityRegistry()
    registry.register(Capability(
        capability_id="core.status",
        name="Status",
        description="System status",
        owner="test",
        command_examples=["status"],
        status_provider=lambda: CoreStatus.OK,
        risk=RiskLevel.READ_ONLY,
        requires_confirmation=False,
        tool_name="system.status",
    ))
    _register_brain_plan(registry)
    job_store = JobStore()

    mock_result = ActionResult(
        action_id="123",
        tool_name="system.status",
        status=ActionStatus.ERROR,
        message="Failure result",
    )
    broker = MockActionBroker(mock_result)
    engine = TaskEngine(registry=registry, job_store=job_store, broker=broker)

    result = engine.submit(goal="status", domain="core")

    # Should execute and complete job as FAILED
    assert result["job_id"] is not None
    job = job_store.get(result["job_id"])
    assert job is not None
    assert job.status == JobStatus.FAILED
    assert result["status"] == "FAILED"
    assert len(broker.calls) == 1


def main():
    print(f"\n{INFO} === CORE-4C: Safe Honest Execution Checker ===\n")
    check("Unregistered capability returns BLOCKED immediately, no job created", test_unregistered_capability)
    check("Unconfigured capability submits job but completes as NOT_CONFIGURED", test_unconfigured_capability)
    check("Low risk (non-read-only) capability submits job but completes as NEEDS_CONFIRMATION", test_risky_capability_needs_confirmation)
    check("Capability with no tool name completes job as UNSUPPORTED", test_no_tool_name_unsupported)
    check("Safe/read-only step executes through ActionBroker without faking later-step completion", test_safe_read_only_success)
    check("Safe/read-only capability failure updates job status to FAILED honestly", test_safe_read_only_failure)

    print()
    if _failures:
        print(f"{FAIL} {len(_failures)} check(s) failed.")
        sys.exit(1)
    else:
        print(f"{PASS} All CORE-4C honest execution checks passed.")
        sys.exit(0)


if __name__ == "__main__":
    main()
