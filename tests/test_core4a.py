"""
tests/test_core4a.py
~~~~~~~~~~~~~~~~~~~~
Pytest test suite for CORE-4A: Universal Task Engine.

Covers:
  - UniversalTask, TaskPlan, TaskStep, ToolBuildContract, MissingCapabilityRequest
  - TaskPlanner (rule-based decomposition)
  - CapabilityMatcher (status mapping, gap reporting)
  - TaskEngine (submit, plan_only, blocking logic)
"""
from __future__ import annotations

import pytest

from jarvis.backend.permissions import RiskLevel
from jarvis.core.capability_matcher import CapabilityMatcher
from jarvis.core.capability_registry import Capability, CapabilityRegistry
from jarvis.core.job_store import JobStore
from jarvis.core.result import CoreStatus
from jarvis.core.task_engine import TaskEngine
from jarvis.core.task_planner import TaskPlanner as CoreTaskPlanner
from jarvis.core.universal_task import (
    BuildType,
    MissingCapabilityRequest,
    StepStatus,
    TaskPlan,
    TaskStatus,
    TaskStep,
    ToolBuildContract,
    UniversalTask,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def minimal_registry() -> CapabilityRegistry:
    """Registry with two basic capabilities: core.status and brain.plan."""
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
    ))
    registry.register(Capability(
        capability_id="brain.plan",
        name="Brain Plan",
        description="Plan",
        owner="test",
        command_examples=["plan"],
        status_provider=lambda: CoreStatus.OK,
        risk=RiskLevel.READ_ONLY,
        requires_confirmation=False,
    ))
    return registry


@pytest.fixture
def empty_registry() -> CapabilityRegistry:
    return CapabilityRegistry()


@pytest.fixture
def job_store() -> JobStore:
    return JobStore()


@pytest.fixture
def engine_minimal(minimal_registry: CapabilityRegistry, job_store: JobStore) -> TaskEngine:
    return TaskEngine(registry=minimal_registry, job_store=job_store)


@pytest.fixture
def engine_empty(empty_registry: CapabilityRegistry, job_store: JobStore) -> TaskEngine:
    return TaskEngine(registry=empty_registry, job_store=job_store)


# ---------------------------------------------------------------------------
# UniversalTask
# ---------------------------------------------------------------------------

class TestUniversalTask:
    def test_initial_state(self):
        task = UniversalTask(goal="Test goal", domain="web")
        assert task.goal == "Test goal"
        assert task.domain == "web"
        assert task.status == TaskStatus.PENDING
        assert task.plan is None
        assert task.job_id is None
        assert task.error is None
        assert task.missing_capabilities == []

    def test_to_dict(self):
        task = UniversalTask(goal="Test", domain="core")
        d = task.to_dict()
        assert d["goal"] == "Test"
        assert d["domain"] == "core"
        assert d["status"] == "PENDING"
        assert d["plan"] is None
        assert d["job_id"] is None
        assert isinstance(d["created_at"], str)

    def test_task_id_is_unique(self):
        t1 = UniversalTask(goal="A", domain="web")
        t2 = UniversalTask(goal="B", domain="web")
        assert t1.task_id != t2.task_id

    def test_status_mutation(self):
        task = UniversalTask(goal="X", domain="core")
        task.status = TaskStatus.EXECUTING
        assert task.status == TaskStatus.EXECUTING


# ---------------------------------------------------------------------------
# TaskStep
# ---------------------------------------------------------------------------

class TestTaskStep:
    def test_defaults(self):
        step = TaskStep(description="Do something")
        assert step.capability_id is None
        assert step.step_status == StepStatus.MISSING
        assert step.risk == RiskLevel.READ_ONLY
        assert step.requires_confirmation is False

    def test_with_capability(self):
        step = TaskStep(description="Search", capability_id="web.search")
        assert step.capability_id == "web.search"

    def test_to_dict_keys(self):
        step = TaskStep(description="Step", capability_id="core.help")
        d = step.to_dict()
        for key in ("step_id", "description", "capability_id", "step_status", "risk", "params"):
            assert key in d

    def test_unique_step_ids(self):
        s1 = TaskStep(description="A")
        s2 = TaskStep(description="B")
        assert s1.step_id != s2.step_id


# ---------------------------------------------------------------------------
# TaskPlan
# ---------------------------------------------------------------------------

class TestTaskPlan:
    def test_empty_plan(self):
        plan = TaskPlan()
        assert plan.steps == []
        assert plan.overall_status == StepStatus.MISSING

    def test_overall_status_all_ready(self):
        steps = [
            TaskStep(description="A", step_status=StepStatus.READY),
            TaskStep(description="B", step_status=StepStatus.READY),
        ]
        plan = TaskPlan(steps=steps)
        assert plan.overall_status == StepStatus.READY

    def test_overall_status_partial(self):
        steps = [
            TaskStep(description="A", step_status=StepStatus.READY),
            TaskStep(description="B", step_status=StepStatus.PARTIAL),
        ]
        plan = TaskPlan(steps=steps)
        assert plan.overall_status == StepStatus.PARTIAL

    def test_overall_status_missing_blocks(self):
        steps = [
            TaskStep(description="A", step_status=StepStatus.READY),
            TaskStep(description="B", step_status=StepStatus.MISSING),
        ]
        plan = TaskPlan(steps=steps)
        assert plan.overall_status in (StepStatus.BLOCKED, StepStatus.MISSING)

    def test_requires_confirmation_false(self):
        plan = TaskPlan(steps=[TaskStep(description="A", requires_confirmation=False)])
        assert plan.requires_confirmation is False

    def test_requires_confirmation_true(self):
        plan = TaskPlan(steps=[TaskStep(description="A", requires_confirmation=True)])
        assert plan.requires_confirmation is True

    def test_to_dict(self):
        plan = TaskPlan(steps=[TaskStep(description="A")], summary="Test")
        d = plan.to_dict()
        assert "plan_id" in d
        assert "steps" in d
        assert d["summary"] == "Test"


# ---------------------------------------------------------------------------
# ToolBuildContract
# ---------------------------------------------------------------------------

class TestToolBuildContract:
    def test_creation(self):
        bc = ToolBuildContract(
            capability_id="notes.create",
            tool_name="notes_create",
            description="Creates a note",
            build_type=BuildType.PYTHON_TOOL,
            estimated_effort="low",
            auto_buildable=True,
        )
        assert bc.auto_buildable is True
        assert bc.build_type == BuildType.PYTHON_TOOL

    def test_to_dict(self):
        bc = ToolBuildContract(
            capability_id="x",
            tool_name="x_tool",
            description="desc",
        )
        d = bc.to_dict()
        assert "contract_id" in d
        assert d["auto_buildable"] is False

    def test_unique_ids(self):
        b1 = ToolBuildContract(capability_id="a", tool_name="a", description="a")
        b2 = ToolBuildContract(capability_id="b", tool_name="b", description="b")
        assert b1.contract_id != b2.contract_id


# ---------------------------------------------------------------------------
# MissingCapabilityRequest
# ---------------------------------------------------------------------------

class TestMissingCapabilityRequest:
    def test_creation(self):
        req = MissingCapabilityRequest(
            step_id="step-001",
            capability_id_needed="voice.status",
            description="Voice not configured",
        )
        assert req.capability_id_needed == "voice.status"
        assert req.build_contract is None

    def test_with_build_contract(self):
        bc = ToolBuildContract(
            capability_id="notes.create",
            tool_name="notes_create",
            description="Note tool",
            build_type=BuildType.PYTHON_TOOL,
            auto_buildable=True,
        )
        req = MissingCapabilityRequest(
            step_id="s1",
            capability_id_needed="notes.create",
            description="Notes not available",
            build_contract=bc,
        )
        d = req.to_dict()
        assert d["build_contract"] is not None
        assert d["build_contract"]["auto_buildable"] is True

    def test_to_dict_without_contract(self):
        req = MissingCapabilityRequest(
            step_id="s2",
            capability_id_needed="voice.status",
            description="Missing",
        )
        d = req.to_dict()
        assert d["build_contract"] is None


# ---------------------------------------------------------------------------
# TaskPlanner
# ---------------------------------------------------------------------------

class TestTaskPlanner:
    def setup_method(self):
        self.planner = CoreTaskPlanner()

    def test_web_domain(self):
        task = UniversalTask(goal="Search for Python", domain="web")
        plan = self.planner.plan(task)
        assert len(plan.steps) > 0
        cap_ids = {s.capability_id for s in plan.steps}
        assert "web.search" in cap_ids or "web.research" in cap_ids

    def test_all_steps_start_missing(self):
        for domain in ("web", "file", "core", "android", "voice", "unknown"):
            task = UniversalTask(goal="test", domain=domain)
            plan = self.planner.plan(task)
            for step in plan.steps:
                assert step.step_status == StepStatus.MISSING

    def test_unknown_domain_has_brain_plan(self):
        task = UniversalTask(goal="do something weird", domain="unknown")
        plan = self.planner.plan(task)
        cap_ids = {s.capability_id for s in plan.steps}
        assert "brain.plan" in cap_ids

    def test_mixed_domain_has_brain_plan(self):
        task = UniversalTask(goal="complex task", domain="mixed")
        plan = self.planner.plan(task)
        cap_ids = {s.capability_id for s in plan.steps}
        assert "brain.plan" in cap_ids

    def test_plan_custom(self):
        task = UniversalTask(goal="Custom", domain="core")
        specs = [
            {"description": "Step A", "capability_id": "core.status", "params": {}},
            {"description": "Step B", "capability_id": None, "params": {}},
        ]
        plan = self.planner.plan_custom(task, specs)
        assert len(plan.steps) == 2
        assert plan.steps[0].capability_id == "core.status"
        assert plan.steps[1].capability_id is None

    def test_plan_has_summary(self):
        task = UniversalTask(goal="Find stuff", domain="web")
        plan = self.planner.plan(task)
        assert isinstance(plan.summary, str)
        assert len(plan.summary) > 0

    def test_plan_never_raises(self):
        """Planner must never raise even for edge-case domains."""
        for domain in ("", "nonexistent_domain", "RANDOM_CAPS"):
            task = UniversalTask(goal="test", domain=domain)
            plan = self.planner.plan(task)  # must not raise
            assert isinstance(plan, TaskPlan)


# ---------------------------------------------------------------------------
# CapabilityMatcher
# ---------------------------------------------------------------------------

class TestCapabilityMatcher:
    def test_all_ready(self, minimal_registry):
        matcher = CapabilityMatcher(minimal_registry)
        plan = TaskPlan(steps=[
            TaskStep(description="A", capability_id="core.status"),
            TaskStep(description="B", capability_id="brain.plan"),
        ])
        plan, missing = matcher.match(plan)
        assert len(missing) == 0
        assert all(s.step_status == StepStatus.READY for s in plan.steps)

    def test_unregistered_capability_missing(self, minimal_registry):
        matcher = CapabilityMatcher(minimal_registry)
        plan = TaskPlan(steps=[
            TaskStep(description="Voice", capability_id="voice.status"),
        ])
        plan, missing = matcher.match(plan)
        assert len(missing) == 1
        assert missing[0].capability_id_needed == "voice.status"
        assert plan.steps[0].step_status == StepStatus.MISSING

    def test_none_capability_becomes_ready(self, minimal_registry):
        matcher = CapabilityMatcher(minimal_registry)
        plan = TaskPlan(steps=[
            TaskStep(description="Reasoning step", capability_id=None),
        ])
        plan, missing = matcher.match(plan)
        assert len(missing) == 0
        assert plan.steps[0].step_status == StepStatus.READY

    def test_not_configured_becomes_partial(self, empty_registry):
        empty_registry.register(Capability(
            capability_id="web.search",
            name="Web",
            description="Search",
            owner="test",
            command_examples=[],
            status_provider=lambda: CoreStatus.NOT_CONFIGURED,
            risk=RiskLevel.READ_ONLY,
            requires_confirmation=False,
        ))
        matcher = CapabilityMatcher(empty_registry)
        plan = TaskPlan(steps=[
            TaskStep(description="Search", capability_id="web.search"),
        ])
        plan, missing = matcher.match(plan)
        assert plan.steps[0].step_status == StepStatus.PARTIAL
        assert len(missing) == 0

    def test_failed_capability_blocked(self, empty_registry):
        empty_registry.register(Capability(
            capability_id="android.send",
            name="Android",
            description="Send",
            owner="test",
            command_examples=[],
            status_provider=lambda: CoreStatus.FAILED,
            risk=RiskLevel.LOW_RISK,
            requires_confirmation=False,
        ))
        matcher = CapabilityMatcher(empty_registry)
        plan = TaskPlan(steps=[
            TaskStep(description="Send", capability_id="android.send"),
        ])
        plan, missing = matcher.match(plan)
        assert plan.steps[0].step_status == StepStatus.BLOCKED
        assert len(missing) == 1

    def test_risk_inherited_from_capability(self, empty_registry):
        empty_registry.register(Capability(
            capability_id="app.open",
            name="Open App",
            description="Opens app",
            owner="test",
            command_examples=[],
            status_provider=lambda: CoreStatus.OK,
            risk=RiskLevel.LOW_RISK,
            requires_confirmation=False,
        ))
        matcher = CapabilityMatcher(empty_registry)
        plan = TaskPlan(steps=[
            TaskStep(description="Open", capability_id="app.open"),
        ])
        plan, missing = matcher.match(plan)
        assert plan.steps[0].risk == RiskLevel.LOW_RISK

    def test_requires_confirmation_inherited(self, empty_registry):
        empty_registry.register(Capability(
            capability_id="runtime.stop",
            name="Stop",
            description="Stops runtime",
            owner="test",
            command_examples=[],
            status_provider=lambda: CoreStatus.OK,
            risk=RiskLevel.MEDIUM_RISK,
            requires_confirmation=True,
        ))
        matcher = CapabilityMatcher(empty_registry)
        plan = TaskPlan(steps=[
            TaskStep(description="Stop", capability_id="runtime.stop"),
        ])
        plan, _ = matcher.match(plan)
        assert plan.steps[0].requires_confirmation is True

    def test_summarize(self, minimal_registry):
        matcher = CapabilityMatcher(minimal_registry)
        plan = TaskPlan(steps=[
            TaskStep(description="A", capability_id="core.status"),
        ])
        plan, _ = matcher.match(plan)
        summary = matcher.summarize(plan)
        assert summary["READY"] == 1

    def test_build_contract_for_auto_buildable(self, empty_registry):
        """notes.create is in _AUTO_BUILDABLE_TOOLS, so should get a contract."""
        matcher = CapabilityMatcher(empty_registry)
        plan = TaskPlan(steps=[
            TaskStep(description="Create note", capability_id="notes.create"),
        ])
        plan, missing = matcher.match(plan)
        assert len(missing) == 1
        assert missing[0].build_contract is not None
        assert missing[0].build_contract.auto_buildable is True


# ---------------------------------------------------------------------------
# TaskEngine
# ---------------------------------------------------------------------------

class TestTaskEngine:
    def test_submit_executing(self, engine_minimal):
        result = engine_minimal.submit(goal="sprawdz status", domain="core")
        assert result["status"] in ("EXECUTING", "UNSUPPORTED")
        assert result["job_id"] is not None
        assert result["plan"] is not None

    def test_submit_blocked_empty_registry(self, engine_empty):
        result = engine_empty.submit(goal="sprawdz glos", domain="voice")
        assert result["status"] == "BLOCKED"
        assert result["job_id"] is None
        assert len(result["missing_capabilities"]) > 0

    def test_plan_only_does_not_create_job(self, engine_minimal, job_store):
        result = engine_minimal.plan_only(goal="sprawdz status", domain="core")
        assert result["job_id"] is None
        # No jobs should be created
        assert len(job_store.list()) == 0

    def test_plan_only_returns_plan(self, engine_minimal):
        result = engine_minimal.plan_only(goal="status check", domain="core")
        assert result["plan"] is not None
        assert result["status"] in ("READY", "PARTIAL", "BLOCKED")

    def test_submit_creates_job_in_store(self, engine_minimal, job_store):
        engine_minimal.submit(goal="sprawdz status", domain="core")
        jobs = job_store.list()
        assert len(jobs) == 1
        assert "[UTE]" in jobs[0].title

    def test_missing_summary_empty(self, engine_minimal):
        summary = engine_minimal.missing_summary([])
        assert "Wszystkie" in summary

    def test_missing_summary_with_gaps(self, engine_minimal):
        missing = [
            MissingCapabilityRequest(
                step_id="x", capability_id_needed="voice.status", description="Not configured"
            )
        ]
        summary = engine_minimal.missing_summary(missing)
        assert "voice.status" in summary

    def test_task_has_goal_in_result(self, engine_minimal):
        result = engine_minimal.submit(goal="My specific goal", domain="core")
        assert result["goal"] == "My specific goal"

    def test_task_has_domain_in_result(self, engine_minimal):
        result = engine_minimal.submit(goal="check", domain="core")
        assert result["domain"] == "core"

    def test_submit_plan_only_consistent(self, engine_minimal):
        """submit and plan_only should produce the same plan structure."""
        r1 = engine_minimal.plan_only(goal="sprawdz status", domain="core")
        r2 = engine_minimal.submit(goal="sprawdz status", domain="core")
        # Both should have same number of plan steps
        assert len(r1["plan"]["steps"]) == len(r2["plan"]["steps"])
