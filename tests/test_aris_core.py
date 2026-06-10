from pathlib import Path

from jarvis.backend import server
from jarvis.backend.orchestrator import create_runtime
from tools.check_aris_core import run_aris_core_checks


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_aris_core_checker_passes() -> None:
    failures = [item.to_dict() for item in run_aris_core_checks(PROJECT_ROOT) if not item.passed]
    assert failures == []


def test_core_unknown_action_returns_visible_plan_without_execution(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    result = runtime.handle_user_input("wykonaj nieznaną złożoną automatyzację", source="api")
    assert result["status"] == "PARTIAL"
    assert result["module"] == "brain_planner"
    assert result["details"]["executes_now"] is False


def test_core_debug_is_opt_in(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    normal = runtime.handle_user_input("witam")
    debug = runtime.handle_user_input("witam", include_debug=True)
    assert "debug" not in normal
    assert debug["debug"]["legacy_status"] == "SUCCESS"


def test_required_commands_route_through_core(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    expected = {
        "co możesz zrobić?": "core.help",
        "sprawdź co nie działa": "health.check",
        "pokaż pamięć": "memory.list",
        "pokaż rutyny": "routine.list",
        "odpal Discorda": "app.open",
        "otwórz folder projektu": "file.open_folder",
    }
    for command, capability_id in expected.items():
        assert runtime.handle_user_input(command)["capability_id"] == capability_id


def test_core_api_adapter_uses_standard_result(tmp_path: Path) -> None:
    server._runtime = create_runtime(tmp_path)
    try:
        result = server.core_input(server.CoreInputRequest(message="witam"))
        capabilities = server.core_capabilities()
        assert result["status"] == "OK"
        assert result["module"] == "fast_router"
        assert capabilities["identity"]["primary"] == "A.R.I.S."
    finally:
        server._runtime = None


def test_core_memory_save_uses_broker_permissions(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    blocked = runtime.aris_core().execute_capability("memory.save", {"content": "phase one memory"})
    runtime.set_mode("ASSIST")
    saved = runtime.aris_core().execute_capability("memory.save", {"content": "phase one memory"})
    assert blocked["status"] == "FAILED"
    assert saved["status"] == "OK"
    assert runtime.memory.list_memories()[0].content == "phase one memory"


def test_capability_execute_api_does_not_accept_inline_confirmation(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("CONTROL")
    server._runtime = runtime
    try:
        result = server.core_execute_capability(
            "android.send_file",
            server.CoreCapabilityRequest(
                args={"source": str(tmp_path / "missing.txt")},
                confirmed=True,
                confirmation_kind="voice",
            ),
        )
        unsupported = server.core_execute_capability("app.close", server.CoreCapabilityRequest(confirmed=True))
        invalid = server.core_execute_capability("unknown.capability", server.CoreCapabilityRequest(confirmed=True))
        assert result["status"] == "NEEDS_CONFIRMATION"
        assert unsupported["status"] == "UNSUPPORTED"
        assert invalid["status"] == "UNSUPPORTED"
    finally:
        server._runtime = None
