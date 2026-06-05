from pathlib import Path

from jarvis.backend.action_types import ActionStatus
from jarvis.backend.orchestrator import create_runtime


def test_note_create_is_undoable(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")
    created = runtime.broker.execute(
        "notes.create",
        args={"title": "Undo me", "content": "temporary"},
    )
    assert created.status == ActionStatus.SUCCESS
    assert len(runtime.memory.list_notes()) == 1
    undone = runtime.broker.execute("undo.last", args={})
    assert undone.status == ActionStatus.SUCCESS
    assert runtime.memory.list_notes() == []


def test_undo_reports_error_when_stack_empty(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")
    result = runtime.broker.execute("undo.last", args={})
    assert result.status == ActionStatus.ERROR
    assert "Nothing" in result.message
