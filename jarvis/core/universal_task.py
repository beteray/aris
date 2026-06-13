"""
jarvis.core.universal_task
~~~~~~~~~~~~~~~~~~~~~~~~~~
Data models for the Universal Task Engine (CORE-4A).

Lifecycle:
    UniversalTask is created from a user goal, enriched by TaskPlanner,
    matched by CapabilityMatcher, and then either submitted to JobSystem
    or returned to the user as BLOCKED with MissingCapabilityRequest details.

No fake status. No confirmed=True inline. Every gap is reported honestly.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from jarvis.backend.permissions import RiskLevel
from jarvis.core.task_state import TaskRecord


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class TaskStatus(str, Enum):
    """Lifecycle status of a UniversalTask."""
    PENDING = "PENDING"         # just created, not yet planned
    PLANNING = "PLANNING"       # TaskPlanner is working on it
    READY = "READY"             # all steps are READY, can execute
    PARTIAL = "PARTIAL"         # some steps are PARTIAL, others READY
    BLOCKED = "BLOCKED"         # one or more steps are MISSING
    EXECUTING = "EXECUTING"     # submitted to JobSystem
    DONE = "DONE"               # job completed
    FAILED = "FAILED"           # planning or execution error
    UNSUPPORTED = "UNSUPPORTED" # capability is not registered or not implemented
    NOT_CONFIGURED = "NOT_CONFIGURED" # capability needs configuration
    NEEDS_CONFIRMATION = "NEEDS_CONFIRMATION" # step requires confirmation before execution
    CANCELLED = "CANCELLED"     # task execution was cancelled


class StepStatus(str, Enum):
    """Per-step match status assigned by CapabilityMatcher."""
    READY = "READY"             # capability found and operational
    PARTIAL = "PARTIAL"         # capability found but not fully configured
    MISSING = "MISSING"         # no capability registered for this step
    BLOCKED = "BLOCKED"         # dependency step is MISSING or FAILED
    SKIPPED = "SKIPPED"         # intentionally excluded (e.g. user skipped)


class BuildType(str, Enum):
    """How a missing capability could potentially be fulfilled."""
    PYTHON_TOOL = "PYTHON_TOOL"     # a new tool handler in jarvis/tools/
    PLUGIN = "PLUGIN"               # a user-installable plugin
    EXTERNAL_APP = "EXTERNAL_APP"   # requires installing a third-party app
    MANUAL = "MANUAL"               # requires manual user action; not buildable


# ---------------------------------------------------------------------------
# TaskStep
# ---------------------------------------------------------------------------

@dataclass
class TaskStep:
    """One atomic action within a TaskPlan."""
    description: str
    capability_id: str | None = None
    params: dict[str, Any] = field(default_factory=dict)
    step_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    step_status: StepStatus = StepStatus.MISSING
    risk: RiskLevel = RiskLevel.READ_ONLY
    missing_reason: str | None = None
    requires_confirmation: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "step_id": self.step_id,
            "description": self.description,
            "capability_id": self.capability_id,
            "step_status": self.step_status.value,
            "risk": self.risk.value,
            "requires_confirmation": self.requires_confirmation,
            "missing_reason": self.missing_reason,
            "params": self.params,
        }


# ---------------------------------------------------------------------------
# TaskPlan
# ---------------------------------------------------------------------------

@dataclass
class TaskPlan:
    """Ordered list of TaskSteps produced by TaskPlanner."""
    steps: list[TaskStep] = field(default_factory=list)
    summary: str = ""
    plan_id: str = field(default_factory=lambda: str(uuid.uuid4()))

    @property
    def requires_confirmation(self) -> bool:
        return any(s.requires_confirmation for s in self.steps)

    @property
    def overall_status(self) -> StepStatus:
        """Aggregate status across all steps."""
        statuses = {s.step_status for s in self.steps}
        if not statuses:
            return StepStatus.MISSING
        if StepStatus.MISSING in statuses or StepStatus.BLOCKED in statuses:
            return StepStatus.BLOCKED  # type: ignore[return-value]
        if StepStatus.PARTIAL in statuses:
            return StepStatus.PARTIAL  # type: ignore[return-value]
        return StepStatus.READY

    def to_dict(self) -> dict[str, Any]:
        return {
            "plan_id": self.plan_id,
            "summary": self.summary,
            "requires_confirmation": self.requires_confirmation,
            "overall_status": self.overall_status.value,
            "steps": [s.to_dict() for s in self.steps],
        }


# ---------------------------------------------------------------------------
# ToolBuildContract
# ---------------------------------------------------------------------------

@dataclass
class ToolBuildContract:
    """Specification for a tool A.R.I.S. could build or a plugin to install."""
    capability_id: str
    tool_name: str
    description: str
    inputs: list[str] = field(default_factory=list)
    outputs: list[str] = field(default_factory=list)
    build_type: BuildType = BuildType.MANUAL
    estimated_effort: str = "unknown"
    auto_buildable: bool = False
    contract_id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "contract_id": self.contract_id,
            "capability_id": self.capability_id,
            "tool_name": self.tool_name,
            "description": self.description,
            "inputs": self.inputs,
            "outputs": self.outputs,
            "build_type": self.build_type.value,
            "estimated_effort": self.estimated_effort,
            "auto_buildable": self.auto_buildable,
        }


# ---------------------------------------------------------------------------
# MissingCapabilityRequest
# ---------------------------------------------------------------------------

@dataclass
class MissingCapabilityRequest:
    """Structured gap report for one missing TaskStep capability."""
    step_id: str
    capability_id_needed: str
    description: str
    build_contract: ToolBuildContract | None = None
    request_id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "step_id": self.step_id,
            "capability_id_needed": self.capability_id_needed,
            "description": self.description,
            "build_contract": self.build_contract.to_dict() if self.build_contract else None,
        }


# ---------------------------------------------------------------------------
# UniversalTask
# ---------------------------------------------------------------------------

@dataclass
class UniversalTask:
    """
    High-level task container.

    Created from a raw user goal, enriched through planning and capability
    matching, then either executed via JobSystem or returned as BLOCKED.
    """
    goal: str
    domain: str
    task_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    status: TaskStatus = TaskStatus.PENDING
    plan: TaskPlan | None = None
    job_id: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    error: str | None = None
    missing_capabilities: list[MissingCapabilityRequest] = field(default_factory=list)
    execution: TaskRecord | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "goal": self.goal,
            "domain": self.domain,
            "status": self.status.value,
            "plan": self.plan.to_dict() if self.plan else None,
            "job_id": self.job_id,
            "created_at": self.created_at.isoformat(),
            "error": self.error,
            "missing_capabilities": [m.to_dict() for m in self.missing_capabilities],
            "execution": self.execution.to_dict() if self.execution else None,
        }
