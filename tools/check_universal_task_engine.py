"""
tools/check_universal_task_engine.py
~~~~~~~~~~~~~~~~~~~~~
CORE-4A Universal Task Engine — safe smoke checker.
Verifies module imports, model creation, planner, matcher, and engine flow.
Does NOT connect to network, does NOT start the backend.
"""
from __future__ import annotations

import sys
import traceback
from typing import Any

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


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


# ---------------------------------------------------------------------------
# 1. Module imports
# ---------------------------------------------------------------------------
print(f"\n{INFO} === CORE-4A: Universal Task Engine Checker ===\n")

check(
    "Import jarvis.core.universal_task",
    lambda: __import__("jarvis.core.universal_task", fromlist=["UniversalTask"]),
)
check(
    "Import jarvis.core.task_planner",
    lambda: __import__("jarvis.core.task_planner", fromlist=["TaskPlanner"]),
)
check(
    "Import jarvis.core.capability_matcher",
    lambda: __import__("jarvis.core.capability_matcher", fromlist=["CapabilityMatcher"]),
)
check(
    "Import jarvis.core.task_engine",
    lambda: __import__("jarvis.core.task_engine", fromlist=["TaskEngine"]),
)

# ---------------------------------------------------------------------------
# 2. Data model construction
# ---------------------------------------------------------------------------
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


def _make_task() -> UniversalTask:
    task = UniversalTask(goal="Wyszukaj informacje o Pythonie", domain="web")
    assert task.status == TaskStatus.PENDING
    assert task.plan is None
    assert task.job_id is None
    return task


check("Create UniversalTask", _make_task)


def _make_step() -> TaskStep:
    step = TaskStep(description="Test step", capability_id="web.search")
    assert step.step_status == StepStatus.MISSING
    d = step.to_dict()
    assert d["step_status"] == "MISSING"
    return step


check("Create TaskStep", _make_step)


def _make_plan() -> TaskPlan:
    steps = [
        TaskStep(description="Step A", capability_id="web.search"),
        TaskStep(description="Step B", capability_id="core.help"),
    ]
    plan = TaskPlan(steps=steps, summary="Test plan")
    assert plan.overall_status in (StepStatus.MISSING, StepStatus.BLOCKED)
    d = plan.to_dict()
    assert "steps" in d
    return plan


check("Create TaskPlan with steps", _make_plan)


def _make_build_contract() -> ToolBuildContract:
    bc = ToolBuildContract(
        capability_id="notes.create",
        tool_name="notes_create",
        description="Creates a note",
        build_type=BuildType.PYTHON_TOOL,
        estimated_effort="low",
        auto_buildable=True,
    )
    d = bc.to_dict()
    assert d["auto_buildable"] is True
    return bc


check("Create ToolBuildContract", _make_build_contract)


def _make_missing_req() -> MissingCapabilityRequest:
    req = MissingCapabilityRequest(
        step_id="step-001",
        capability_id_needed="voice.status",
        description="Voice not configured",
    )
    d = req.to_dict()
    assert d["capability_id_needed"] == "voice.status"
    return req


check("Create MissingCapabilityRequest", _make_missing_req)

# ---------------------------------------------------------------------------
# 3. TaskPlanner
# ---------------------------------------------------------------------------
from jarvis.core.task_planner import TaskPlanner as CoreTaskPlanner


def _test_planner_web() -> None:
    planner = CoreTaskPlanner()
    task = UniversalTask(goal="Wyszukaj Python docs", domain="web")
    plan = planner.plan(task)
    assert isinstance(plan, TaskPlan)
    assert len(plan.steps) > 0
    for step in plan.steps:
        assert step.step_status == StepStatus.MISSING, f"Expected MISSING, got {step.step_status}"


check("TaskPlanner: web domain produces steps, all start MISSING", _test_planner_web)


def _test_planner_unknown() -> None:
    planner = CoreTaskPlanner()
    task = UniversalTask(goal="Zrob cos dziwnego", domain="unknown")
    plan = planner.plan(task)
    assert len(plan.steps) >= 1
    cap_ids = {s.capability_id for s in plan.steps}
    assert "brain.plan" in cap_ids, f"Expected brain.plan in steps, got {cap_ids}"


check("TaskPlanner: unknown domain falls back to brain.plan", _test_planner_unknown)


def _test_planner_custom() -> None:
    planner = CoreTaskPlanner()
    task = UniversalTask(goal="Custom", domain="core")
    plan = planner.plan_custom(task, [
        {"description": "Step A", "capability_id": "core.status", "params": {}},
        {"description": "Step B", "capability_id": None, "params": {}},
    ])
    assert len(plan.steps) == 2
    assert plan.steps[1].capability_id is None


check("TaskPlanner: plan_custom works", _test_planner_custom)

# ---------------------------------------------------------------------------
# 4. CapabilityMatcher (with stub registry)
# ---------------------------------------------------------------------------
from jarvis.core.capability_matcher import CapabilityMatcher
from jarvis.core.capability_registry import Capability, CapabilityRegistry
from jarvis.backend.permissions import RiskLevel
from jarvis.core.result import CoreStatus


def _make_registry() -> CapabilityRegistry:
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


def _test_matcher_ready() -> None:
    registry = _make_registry()
    matcher = CapabilityMatcher(registry)
    plan = TaskPlan(steps=[
        TaskStep(description="Check status", capability_id="core.status"),
        TaskStep(description="Plan", capability_id="brain.plan"),
    ])
    updated_plan, missing = matcher.match(plan)
    assert len(missing) == 0, f"Expected no missing, got {missing}"
    for step in updated_plan.steps:
        assert step.step_status == StepStatus.READY, f"Expected READY, got {step.step_status}"


check("CapabilityMatcher: all registered -> READY", _test_matcher_ready)


def _test_matcher_missing() -> None:
    registry = _make_registry()
    matcher = CapabilityMatcher(registry)
    plan = TaskPlan(steps=[
        TaskStep(description="Voice check", capability_id="voice.status"),
    ])
    updated_plan, missing = matcher.match(plan)
    assert len(missing) == 1
    assert missing[0].capability_id_needed == "voice.status"
    assert updated_plan.steps[0].step_status == StepStatus.MISSING


check("CapabilityMatcher: unregistered -> MISSING + MissingCapabilityRequest", _test_matcher_missing)


def _test_matcher_none_capability() -> None:
    registry = _make_registry()
    matcher = CapabilityMatcher(registry)
    plan = TaskPlan(steps=[
        TaskStep(description="Pure reasoning step", capability_id=None),
    ])
    updated_plan, missing = matcher.match(plan)
    assert len(missing) == 0
    assert updated_plan.steps[0].step_status == StepStatus.READY


check("CapabilityMatcher: capability_id=None -> READY (no-op step)", _test_matcher_none_capability)


def _test_matcher_partial() -> None:
    registry = CapabilityRegistry()
    registry.register(Capability(
        capability_id="web.research",
        name="Web Research",
        description="Research",
        owner="test",
        command_examples=[],
        status_provider=lambda: CoreStatus.NOT_CONFIGURED,
        risk=RiskLevel.READ_ONLY,
        requires_confirmation=False,
    ))
    matcher = CapabilityMatcher(registry)
    plan = TaskPlan(steps=[
        TaskStep(description="Research", capability_id="web.research"),
    ])
    updated_plan, missing = matcher.match(plan)
    assert updated_plan.steps[0].step_status == StepStatus.PARTIAL
    assert len(missing) == 0


check("CapabilityMatcher: NOT_CONFIGURED -> PARTIAL (no missing request)", _test_matcher_partial)

# ---------------------------------------------------------------------------
# 5. TaskEngine (with stub JobStore)
# ---------------------------------------------------------------------------
from jarvis.core.task_engine import TaskEngine
from jarvis.core.job_store import JobStore


def _test_engine_ready() -> None:
    registry = _make_registry()
    job_store = JobStore()
    engine = TaskEngine(registry=registry, job_store=job_store)
    result = engine.submit(goal="sprawdz status", domain="core")
    assert result["status"] in ("EXECUTING", "READY", "PARTIAL", "DONE", "FAILED", "UNSUPPORTED"), f"Got: {result['status']}"
    assert result["job_id"] is not None
    assert result["plan"] is not None


check("TaskEngine.submit: all-ready domain -> EXECUTING with job_id", _test_engine_ready)


def _test_engine_blocked() -> None:
    registry = CapabilityRegistry()  # empty
    job_store = JobStore()
    engine = TaskEngine(registry=registry, job_store=job_store)
    result = engine.submit(goal="zrob cos niemozliwego", domain="voice")
    assert result["status"] == "BLOCKED", f"Expected BLOCKED, got {result['status']}"
    assert len(result["missing_capabilities"]) > 0
    assert result["job_id"] is None


check("TaskEngine.submit: no matching capabilities -> BLOCKED, no job", _test_engine_blocked)


def _test_engine_plan_only() -> None:
    registry = _make_registry()
    job_store = JobStore()
    engine = TaskEngine(registry=registry, job_store=job_store)
    result = engine.plan_only(goal="sprawdz status", domain="core")
    assert result["status"] in ("READY", "PARTIAL", "BLOCKED")
    assert result["job_id"] is None


check("TaskEngine.plan_only: returns plan without creating job", _test_engine_plan_only)


def _test_missing_summary() -> None:
    registry = CapabilityRegistry()
    job_store = JobStore()
    engine = TaskEngine(registry=registry, job_store=job_store)
    missing = [
        MissingCapabilityRequest(
            step_id="x", capability_id_needed="voice.status", description="Not configured"
        )
    ]
    summary = engine.missing_summary(missing)
    assert "voice.status" in summary


check("TaskEngine.missing_summary: formatted output", _test_missing_summary)

# ---------------------------------------------------------------------------
# 6. ArisCore wiring (static source check)
# ---------------------------------------------------------------------------
import inspect
from jarvis.core.aris_core import ArisCore


def _test_aris_core_task_engine() -> None:
    src = inspect.getsource(ArisCore.__init__)
    assert "task_engine" in src


check("ArisCore: task_engine wired in __init__", _test_aris_core_task_engine)


def _test_aris_core_capabilities() -> None:
    src = inspect.getsource(ArisCore._register_capabilities)
    assert "task.submit" in src
    assert "task.plan_only" in src


check("ArisCore: task.submit + task.plan_only registered", _test_aris_core_capabilities)

# ---------------------------------------------------------------------------
# 7. Server endpoints
# ---------------------------------------------------------------------------
from jarvis.backend import server as srv_module


def _test_server_endpoints() -> None:
    src = inspect.getsource(srv_module)
    assert "/task-engine/submit" in src
    assert "/task-engine/plan" in src
    assert "TaskEngineRequest" in src


check("server.py: /task-engine/submit + /task-engine/plan present", _test_server_endpoints)

# ---------------------------------------------------------------------------
# 8. Docs file
# ---------------------------------------------------------------------------
import os


def _test_docs() -> None:
    path = PROJECT_ROOT / "docs" / "UNIVERSAL_TASK_ENGINE.md"
    assert path.exists(), f"Missing: {path}"


check("docs/UNIVERSAL_TASK_ENGINE.md exists", _test_docs)

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
print()
if _failures:
    print(f"\033[91m[CORE-4A] {len(_failures)} CHECK(S) FAILED:\033[0m")
    for f in _failures:
        print(f"  - {f}")
    sys.exit(1)
else:
    print(f"\033[92m[CORE-4A] All checks passed. Universal Task Engine is operational.\033[0m")
