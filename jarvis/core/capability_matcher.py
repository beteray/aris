"""
jarvis.core.capability_matcher
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Maps each TaskStep in a TaskPlan to a registered Capability.

Rules (CORE-4A):
  - Looks up step.capability_id in CapabilityRegistry.
  - Sets step.step_status based on Capability.status.
  - Generates MissingCapabilityRequest for each gap.
  - Never fakes capability as available.
  - Never sets confirmed=True.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from jarvis.backend.permissions import RiskLevel
from jarvis.core.result import CoreStatus
from jarvis.core.universal_task import (
    BuildType,
    MissingCapabilityRequest,
    StepStatus,
    TaskPlan,
    TaskStep,
    ToolBuildContract,
)

if TYPE_CHECKING:
    from jarvis.core.capability_registry import CapabilityRegistry


# Map from CoreStatus to StepStatus — explicit, no magic
# CoreStatus values: OK, FAILED, PARTIAL, NOT_CONFIGURED, NEEDS_CONFIRMATION, UNSUPPORTED, CANCELLED
_STATUS_MAP: dict[CoreStatus, StepStatus] = {
    CoreStatus.OK: StepStatus.READY,
    CoreStatus.PARTIAL: StepStatus.PARTIAL,
    CoreStatus.NOT_CONFIGURED: StepStatus.PARTIAL,
    CoreStatus.NEEDS_CONFIRMATION: StepStatus.PARTIAL,
    CoreStatus.FAILED: StepStatus.BLOCKED,
    CoreStatus.UNSUPPORTED: StepStatus.MISSING,
    CoreStatus.CANCELLED: StepStatus.SKIPPED,
}

# Capabilities that could be built as Python tools with low effort
_AUTO_BUILDABLE_TOOLS: set[str] = {
    "notes.create",
    "notes.list",
    "memory.save",
    "memory.search",
    "memory.list",
}

# Capabilities requiring external apps or manual setup
_EXTERNAL_ONLY: set[str] = {
    "android.status",
    "android.send",
    "android.send_file",
    "voice.status",
}


def _build_contract_for(capability_id: str) -> ToolBuildContract | None:
    """
    Return a ToolBuildContract if a missing capability has a known build path.
    Returns None for capabilities that cannot be auto-described.
    """
    if capability_id in _AUTO_BUILDABLE_TOOLS:
        return ToolBuildContract(
            capability_id=capability_id,
            tool_name=capability_id.replace(".", "_"),
            description=f"Python tool handler implementing '{capability_id}'.",
            inputs=["user_input", "context"],
            outputs=["result_text"],
            build_type=BuildType.PYTHON_TOOL,
            estimated_effort="low",
            auto_buildable=True,
        )
    if capability_id in _EXTERNAL_ONLY:
        return ToolBuildContract(
            capability_id=capability_id,
            tool_name=capability_id.replace(".", "_"),
            description=f"Requires external configuration / app for '{capability_id}'.",
            inputs=[],
            outputs=[],
            build_type=BuildType.EXTERNAL_APP,
            estimated_effort="high",
            auto_buildable=False,
        )
    return None


class CapabilityMatcher:
    """
    Matches each TaskStep to a Capability in the CapabilityRegistry.

    Usage:
        matcher = CapabilityMatcher(registry)
        plan, missing = matcher.match(plan)
    """

    def __init__(self, registry: CapabilityRegistry) -> None:
        self._registry = registry

    def match(
        self, plan: TaskPlan
    ) -> tuple[TaskPlan, list[MissingCapabilityRequest]]:
        """
        Mutates each TaskStep in *plan* with its real status.
        Returns (updated_plan, list_of_missing_requests).
        """
        missing: list[MissingCapabilityRequest] = []

        for step in plan.steps:
            if step.capability_id is None:
                # Step explicitly has no capability (e.g. a pure reasoning step)
                step.step_status = StepStatus.READY
                continue

            capability = self._registry.get(step.capability_id)

            if capability is None:
                step.step_status = StepStatus.MISSING
                step.missing_reason = (
                    f"Capability '{step.capability_id}' is not registered in A.R.I.S."
                )
                missing.append(
                    MissingCapabilityRequest(
                        step_id=step.step_id,
                        capability_id_needed=step.capability_id,
                        description=step.missing_reason,
                        build_contract=_build_contract_for(step.capability_id),
                    )
                )
                continue

            # Map capability status → step status
            cap_status = capability.status
            step.step_status = _STATUS_MAP.get(cap_status, StepStatus.PARTIAL)
            step.risk = capability.risk
            step.requires_confirmation = capability.requires_confirmation

            if step.step_status == StepStatus.PARTIAL:
                step.missing_reason = (
                    f"Capability '{step.capability_id}' status is {cap_status.value} "
                    f"— may need configuration."
                )
            elif step.step_status == StepStatus.BLOCKED:
                step.missing_reason = (
                    f"Capability '{step.capability_id}' reported FAILED status "
                    f"(status={cap_status.value}) — capability is blocked."
                )
                missing.append(
                    MissingCapabilityRequest(
                        step_id=step.step_id,
                        capability_id_needed=step.capability_id,
                        description=step.missing_reason,
                        build_contract=None,
                    )
                )

        return plan, missing

    def summarize(self, plan: TaskPlan) -> dict[str, int]:
        """Return a count summary of step statuses in the plan."""
        counts: dict[str, int] = {s.value: 0 for s in StepStatus}
        for step in plan.steps:
            counts[step.step_status.value] += 1
        return counts
