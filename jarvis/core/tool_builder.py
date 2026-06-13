"""
jarvis.core.tool_builder
~~~~~~~~~~~~~~~~~~~~~~~~
Foundation for safely proposing and planning new capabilities.
Turns MissingCapabilityRequest into a safe ToolBuildPlan.
Does NOT execute generated code automatically.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from jarvis.backend.permissions import RiskLevel
from jarvis.core.universal_task import MissingCapabilityRequest


class ToolBuildStatus(str, Enum):
    PROPOSED = "PROPOSED"
    PLANNING = "PLANNING"
    NEEDS_CONFIRMATION = "NEEDS_CONFIRMATION"
    READY_TO_GENERATE = "READY_TO_GENERATE"
    GENERATED = "GENERATED"
    TESTING_REQUIRED = "TESTING_REQUIRED"
    READY_TO_REGISTER = "READY_TO_REGISTER"
    REGISTERED = "REGISTERED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    BLOCKED = "BLOCKED"


@dataclass
class ToolBuildStep:
    title: str
    description: str
    step_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    status: ToolBuildStatus = ToolBuildStatus.PROPOSED
    writes_files: bool = False
    executes_code: bool = False
    requires_confirmation: bool = False
    risk_level: RiskLevel = RiskLevel.READ_ONLY

    def to_dict(self) -> dict[str, Any]:
        return {
            "step_id": self.step_id,
            "title": self.title,
            "description": self.description,
            "status": self.status.value,
            "writes_files": self.writes_files,
            "executes_code": self.executes_code,
            "requires_confirmation": self.requires_confirmation,
            "risk_level": self.risk_level.value,
        }


@dataclass
class ToolBuildPlan:
    source_missing_capability_id: str
    capability_name: str
    purpose: str
    suggested_tool_type: str
    plan_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    risk_level: RiskLevel = RiskLevel.READ_ONLY
    permissions_needed: list[str] = field(default_factory=list)
    files_to_create: list[str] = field(default_factory=list)
    files_to_modify: list[str] = field(default_factory=list)
    tests_to_create: list[str] = field(default_factory=list)
    expected_inputs: dict[str, Any] = field(default_factory=dict)
    expected_outputs: dict[str, Any] = field(default_factory=dict)
    safety_notes: str = ""
    rollback_plan: str = ""
    status: ToolBuildStatus = ToolBuildStatus.PROPOSED
    steps: list[ToolBuildStep] = field(default_factory=list)

    @property
    def can_generate_now(self) -> bool:
        return self.status == ToolBuildStatus.READY_TO_GENERATE

    @property
    def requires_confirmation(self) -> bool:
        return self.status in {ToolBuildStatus.NEEDS_CONFIRMATION, ToolBuildStatus.TESTING_REQUIRED}

    @property
    def next_safe_step(self) -> str | None:
        if self.status == ToolBuildStatus.BLOCKED:
            return "This capability request is blocked due to safety violations."
        if self.status == ToolBuildStatus.NEEDS_CONFIRMATION:
            return "Please review the proposed plan and confirm generation."
        if self.status == ToolBuildStatus.READY_TO_GENERATE:
            return "Plan confirmed. Ready to generate scaffold files (dry-run available)."
        if self.status == ToolBuildStatus.GENERATED:
            return "Files generated. Please review and run tests."
        if self.status == ToolBuildStatus.TESTING_REQUIRED:
            return "Tests are required before this tool can be registered."
        if self.status == ToolBuildStatus.READY_TO_REGISTER:
            return "Tests passed. Ready to register capability."
        return "Waiting for planning."

    def to_dict(self) -> dict[str, Any]:
        return {
            "plan_id": self.plan_id,
            "source_missing_capability_id": self.source_missing_capability_id,
            "capability_name": self.capability_name,
            "purpose": self.purpose,
            "suggested_tool_type": self.suggested_tool_type,
            "risk_level": self.risk_level.value,
            "permissions_needed": self.permissions_needed,
            "files_to_create": self.files_to_create,
            "files_to_modify": self.files_to_modify,
            "tests_to_create": self.tests_to_create,
            "expected_inputs": self.expected_inputs,
            "expected_outputs": self.expected_outputs,
            "safety_notes": self.safety_notes,
            "rollback_plan": self.rollback_plan,
            "status": self.status.value,
            "can_generate_now": self.can_generate_now,
            "requires_confirmation": self.requires_confirmation,
            "next_safe_step": self.next_safe_step,
            "steps": [s.to_dict() for s in self.steps],
        }


@dataclass
class ToolManifest:
    capability_id: str
    name: str
    description: str
    tool_type: str
    entrypoint: str
    inputs_schema: dict[str, Any]
    outputs_schema: dict[str, Any]
    permissions: list[str]
    risk_level: RiskLevel
    tests: list[str]
    rollback: str
    created_by: str
    version: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "capability_id": self.capability_id,
            "name": self.name,
            "description": self.description,
            "tool_type": self.tool_type,
            "entrypoint": self.entrypoint,
            "inputs_schema": self.inputs_schema,
            "outputs_schema": self.outputs_schema,
            "permissions": self.permissions,
            "risk_level": self.risk_level.value,
            "tests": self.tests,
            "rollback": self.rollback,
            "created_by": self.created_by,
            "version": self.version,
        }


@dataclass
class SafetyReview:
    approved: bool
    blocked_reasons: list[str] = field(default_factory=list)
    required_confirmations: list[str] = field(default_factory=list)
    unsafe_patterns: list[str] = field(default_factory=list)
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "approved": self.approved,
            "blocked_reasons": self.blocked_reasons,
            "required_confirmations": self.required_confirmations,
            "unsafe_patterns": self.unsafe_patterns,
            "notes": self.notes,
        }


class ToolBuilder:
    """
    Deterministic rule-based planner that converts MissingCapabilityRequests
    into safe ToolBuildPlans. Ensures unsafe requests are BLOCKED.
    """
    def __init__(self) -> None:
        self._plans: dict[str, ToolBuildPlan] = {}

        # Known unsafe patterns that automatically block generation
        self.unsafe_keywords = [
            "delete system32",
            "steal password",
            "hack",
            "bypass authentication",
            "rm -rf",
            "format c:",
            "drop table",
        ]

    def _review_safety(self, purpose: str, capability_name: str) -> SafetyReview:
        text = f"{purpose} {capability_name}".lower()
        for kw in self.unsafe_keywords:
            if kw in text:
                return SafetyReview(
                    approved=False,
                    blocked_reasons=[f"Request contains unsafe keyword: '{kw}'"],
                    unsafe_patterns=[kw],
                    notes="Action is permanently blocked for safety.",
                )
        return SafetyReview(
            approved=True,
            required_confirmations=["User must approve file creation", "User must review dry-run output"],
            notes="Standard safety checks passed.",
        )

    def build_plan_from_request(self, request: MissingCapabilityRequest) -> ToolBuildPlan:
        # Evaluate safety
        purpose = request.description
        cap_name = request.capability_id_needed

        review = self._review_safety(purpose, cap_name)

        if not review.approved:
            plan = ToolBuildPlan(
                source_missing_capability_id=request.request_id,
                capability_name=cap_name,
                purpose=purpose,
                suggested_tool_type="UNKNOWN",
                status=ToolBuildStatus.BLOCKED,
                safety_notes=" ".join(review.blocked_reasons),
                risk_level=RiskLevel.HIGH_RISK,
            )
            self._plans[plan.plan_id] = plan
            return plan

        # Safe plan generation
        contract = request.build_contract
        suggested_type = contract.build_type.value if contract else "PYTHON_TOOL"

        safe_name = cap_name.replace(".", "_")

        plan = ToolBuildPlan(
            source_missing_capability_id=request.request_id,
            capability_name=cap_name,
            purpose=purpose,
            suggested_tool_type=suggested_type,
            status=ToolBuildStatus.NEEDS_CONFIRMATION,
            risk_level=RiskLevel.READ_ONLY,
            permissions_needed=["write_file: jarvis/tools"],
            files_to_create=[f"jarvis/tools/{safe_name}.py"],
            tests_to_create=[f"tests/test_{safe_name}.py"],
            expected_inputs={i: "string" for i in (contract.inputs if contract else [])},
            expected_outputs={o: "string" for o in (contract.outputs if contract else [])},
            safety_notes="Dry-run generation only. Tests are required.",
            rollback_plan=f"Delete jarvis/tools/{safe_name}.py and tests/test_{safe_name}.py",
            steps=[
                ToolBuildStep(
                    title="Review Plan",
                    description="User reviews and confirms the proposed tool build plan.",
                    requires_confirmation=True,
                ),
                ToolBuildStep(
                    title="Generate Scaffolding",
                    description="Generate dry-run code and write to disk upon confirmation.",
                    writes_files=True,
                ),
                ToolBuildStep(
                    title="Write Tests",
                    description="Generate tests for the capability.",
                    writes_files=True,
                ),
                ToolBuildStep(
                    title="Run Tests",
                    description="User manually runs tests to confirm safety.",
                    executes_code=True,
                    requires_confirmation=True,
                ),
            ]
        )
        self._plans[plan.plan_id] = plan
        return plan

    def get_plan(self, plan_id: str) -> ToolBuildPlan | None:
        return self._plans.get(plan_id)

    def get_all_plans(self) -> list[ToolBuildPlan]:
        return list(self._plans.values())

    def cancel_plan(self, plan_id: str) -> ToolBuildPlan | None:
        plan = self._plans.get(plan_id)
        if plan and plan.status not in {ToolBuildStatus.REGISTERED, ToolBuildStatus.FAILED, ToolBuildStatus.BLOCKED}:
            plan.status = ToolBuildStatus.CANCELLED
        return plan
