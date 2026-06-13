import pytest
from jarvis.core.tool_builder import ToolBuilder, ToolBuildStatus
from jarvis.core.universal_task import MissingCapabilityRequest, ToolBuildContract, BuildType
from jarvis.backend.permissions import RiskLevel

def test_tool_builder_blocks_unsafe_requests():
    tb = ToolBuilder()
    req = MissingCapabilityRequest(
        step_id="step-1",
        capability_id_needed="sys.delete",
        description="delete system32 and wipe drives"
    )
    plan = tb.build_plan_from_request(req)
    assert plan.status == ToolBuildStatus.BLOCKED
    assert plan.risk_level == RiskLevel.HIGH_RISK
    assert "unsafe keyword: 'delete system32'" in plan.safety_notes
    assert plan.can_generate_now is False

def test_tool_builder_creates_safe_plan():
    tb = ToolBuilder()
    contract = ToolBuildContract(
        capability_id="vision.cluster_faces",
        tool_name="cluster_faces",
        description="Cluster faces from photos",
        build_type=BuildType.PYTHON_TOOL
    )
    req = MissingCapabilityRequest(
        step_id="step-2",
        capability_id_needed="vision.cluster_faces",
        description="Cluster faces",
        build_contract=contract
    )
    plan = tb.build_plan_from_request(req)
    assert plan.status == ToolBuildStatus.NEEDS_CONFIRMATION
    assert plan.risk_level == RiskLevel.READ_ONLY
    assert "jarvis/tools/vision_cluster_faces.py" in plan.files_to_create
    assert "tests/test_vision_cluster_faces.py" in plan.tests_to_create
    assert plan.requires_confirmation is True

    assert len(plan.steps) == 4
    assert plan.steps[0].title == "Review Plan"
    assert plan.steps[1].title == "Generate Scaffolding"
    assert plan.steps[2].title == "Write Tests"
    assert plan.steps[3].title == "Run Tests"

def test_tool_builder_get_all_plans():
    tb = ToolBuilder()
    req = MissingCapabilityRequest(
        step_id="step-1",
        capability_id_needed="random.capability",
        description="Just a safe capability"
    )
    plan = tb.build_plan_from_request(req)
    assert len(tb.get_all_plans()) == 1
    assert tb.get_plan(plan.plan_id) == plan

def test_tool_builder_cancel_plan():
    tb = ToolBuilder()
    req = MissingCapabilityRequest(
        step_id="step-1",
        capability_id_needed="random.capability",
        description="Just a safe capability"
    )
    plan = tb.build_plan_from_request(req)
    tb.cancel_plan(plan.plan_id)
    assert plan.status == ToolBuildStatus.CANCELLED
