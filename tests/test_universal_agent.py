from pathlib import Path

from jarvis.backend.orchestrator import create_runtime
from tools.check_universal_agent import run_universal_agent_checks


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_universal_agent_checker_passes() -> None:
    failures = [item.to_dict() for item in run_universal_agent_checks(PROJECT_ROOT) if not item.passed]
    assert failures == []


def test_intent_frame_and_plan_are_structured(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    result = runtime.handle_user_input("Aris, nie wiem co zrobić z tym folderem")

    frame = result["details"]["intent_frame"]
    plan = result["details"]["agent_plan"]
    assert frame["domain"] == "file"
    assert frame["intent_type"] == "planning"
    assert plan["status"] == "PARTIAL"
    assert plan["executes_now"] is False
    assert plan["steps"]


def test_sensitive_memory_candidate_is_not_saved(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    before = len(runtime.memory.list_memories())
    result = runtime.handle_user_input("Aris, zapamiętaj że token: sk-123456789012345678901234567890")

    frame = result["details"]["intent_frame"]
    assert frame["should_remember"] is True
    assert frame["memory_sensitivity"] == "SEVERE_SECRET"
    assert frame["memory_action"] == "do_not_store_sensitive"
    assert len(runtime.memory.list_memories()) == before


def test_context_adaptation_uses_visible_project_context(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.context_stack.set("current_project", str(tmp_path), source="test")
    result = runtime.handle_user_input("Aris, pomóż mi z projektem")

    assert result["details"]["intent_frame"]["inferred_context"] == "coding"
    assert "current_project" in result["details"]["intent_frame"]["context_evidence"]
    assert result["details"]["agent_plan"]["executes_now"] is False
