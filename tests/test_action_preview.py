from pathlib import Path

from jarvis.backend.orchestrator import create_runtime


def test_preview_command_returns_plan_without_execution(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")
    runtime.context_stack.set("last_assistant_answer", "Preview text", source="test")

    result = runtime.handle_natural_command("poka\u017c plan: zapisz to i wy\u015blij na telefon")

    assert result["status"] == "DRY_RUN"
    assert result["dry_run"] is True
    assert [item["action"]["tool_name"] for item in result["items"]] == ["notes.create", "android.send_text"]
    assert runtime.memory.list_notes() == []


def test_preview_keeps_context_chooser_when_ambiguous(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.context_stack.set("last_assistant_answer", "Answer", source="test")
    runtime.context_stack.set("clipboard", "Clipboard", source="test")

    result = runtime.handle_natural_command("dry run: zapisz to")

    assert result["status"] == "CLARIFICATION_NEEDED"
    assert result["dry_run"] is True
    assert result["parsed"]["clarification_type"] == "context_choice"


def test_preview_context_choice_stays_non_executing(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")
    runtime.context_stack.set("last_assistant_answer", "Answer", source="test")
    runtime.context_stack.set("clipboard", "Clipboard", source="test")

    pending = runtime.handle_natural_command("symuluj: zapisz to")
    assert pending["status"] == "CLARIFICATION_NEEDED"

    result = runtime.choose_context_candidate("clipboard")

    assert result["status"] == "DRY_RUN"
    assert result["items"][0]["action"]["args"]["content"] == "Clipboard"
    assert runtime.memory.list_notes() == []
