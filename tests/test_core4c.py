"""
tests/test_core4c.py
~~~~~~~~~~~~~~~~~~~~
Pytest suite for CORE-4C: Real Honest Task Loop Foundation.
"""
from __future__ import annotations

import pytest
from typing import Any

from jarvis.backend.permissions import RiskLevel
from jarvis.core.capability_registry import Capability, CapabilityRegistry
from jarvis.core.job_store import JobStore
from jarvis.core.jobs import JobStatus
from jarvis.core.result import CoreStatus
from jarvis.core.task_engine import TaskEngine
from jarvis.core.universal_task import TaskStatus
from jarvis.backend.action_types import ActionResult, ActionStatus


class DummyActionBroker:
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


def test_submit_unregistered_unsupported():
    registry = CapabilityRegistry()
    job_store = JobStore()
    engine = TaskEngine(registry=registry, job_store=job_store)

    result = engine.submit(goal="check status", domain="core")

    assert result["job_id"] is None
    assert result["status"] == "BLOCKED"


def test_submit_unconfigured():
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


def test_submit_requires_confirmation_needs_confirmation():
    registry = CapabilityRegistry()
    registry.register(Capability(
        capability_id="core.status",
        name="Status",
        description="System status",
        owner="test",
        command_examples=["status"],
        status_provider=lambda: CoreStatus.OK,
        risk=RiskLevel.READ_ONLY,
        requires_confirmation=True,  # requires confirmation explicitly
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


def test_submit_safe_read_only_executed():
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
    broker = DummyActionBroker(ActionResult(
        action_id="1",
        tool_name="system.status",
        status=ActionStatus.SUCCESS,
        message="Running status",
    ))
    engine = TaskEngine(registry=registry, job_store=job_store, broker=broker)

    result = engine.submit(goal="status", domain="core")

    assert result["job_id"] is not None
    job = job_store.get(result["job_id"])
    assert job is not None
    assert job.status == JobStatus.UNSUPPORTED
    assert result["status"] == "UNSUPPORTED"
    assert len(broker.calls) == 1
    assert broker.calls[0]["tool_name"] == "system.status"
    assert broker.calls[0]["confirmed"] is False
    assert result["execution"]["completed_steps"] == 1
    assert result["execution"]["progress_percent"] == 50
    assert result["execution"]["steps"][1]["gap_reason"] == "UNSUPPORTED"
