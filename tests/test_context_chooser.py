from pathlib import Path

from jarvis.backend.orchestrator import create_runtime


def test_context_chooser_uses_single_candidate_without_clarification(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.context_stack.set("last_assistant_answer", "Only candidate", source="test")

    parsed = runtime.ncu.parse("zapisz to")

    assert parsed.clarification_needed is False
    assert parsed.actions[0].tool_name == "notes.create"
    assert parsed.actions[0].args["content"] == "Only candidate"


def test_context_chooser_returns_choices_for_multiple_candidates(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.context_stack.set("last_assistant_answer", "Answer", source="test")
    runtime.context_stack.set("clipboard", "Clipboard", source="test")

    parsed = runtime.ncu.parse("wy\u015blij to")

    assert parsed.clarification_needed is True
    assert parsed.clarification_type == "context_choice"
    assert parsed.clarification_question == "Co mam wyslac?"
    assert [choice["id"] for choice in parsed.clarification_choices] == ["last_answer", "clipboard"]


def test_context_choice_selection_continues_pending_action(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")
    runtime.context_stack.set("last_assistant_answer", "Answer", source="test")
    runtime.context_stack.set("clipboard", "Clipboard", source="test")

    pending = runtime.handle_natural_command("zapisz to")
    assert pending["status"] == "CLARIFICATION_NEEDED"
    assert runtime.context_stack.get("pending_context_choice") is not None

    result = runtime.choose_context_candidate("clipboard")

    assert result["status"] == "SUCCESS"
    assert result["selected_context"]["id"] == "clipboard"
    assert runtime.memory.list_notes()[0].content == "Clipboard"
    assert runtime.context_stack.get("pending_context_choice") is None


def test_context_chooser_reports_missing_context(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)

    parsed = runtime.ncu.parse("zapisz to")

    assert parsed.clarification_needed is True
    assert parsed.clarification_type == "context_missing"
    assert parsed.clarification_choices == []
