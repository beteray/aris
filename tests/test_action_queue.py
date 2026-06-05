from pathlib import Path

from jarvis.backend.orchestrator import create_runtime


def test_queue_simulation_does_not_create_note(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")
    result = runtime.handle_natural_command("zapisz notatkę: symulacja", simulate=True)
    assert result["status"] == "SIMULATED"
    assert runtime.memory.list_notes() == []


def test_queue_executes_natural_note_command(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")
    result = runtime.handle_natural_command("zapisz notatkę: działa")
    assert result["status"] == "SUCCESS"
    assert runtime.memory.list_notes()[0].content == "działa"
    assert runtime.context_stack.get("last_note") == "działa"


def test_queue_reports_partial_for_unsupported_close_app(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")
    result = runtime.handle_natural_command("wyłącz Fortnite")
    assert result["status"] == "PARTIAL"
    assert result["items"][0]["status"] == "NOT_CONFIGURED"


def test_queue_blocks_low_risk_in_safe_mode(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    result = runtime.handle_natural_command("zapisz notatkę: blokada")
    assert result["status"] == "BLOCKED"
    assert runtime.memory.list_notes() == []
