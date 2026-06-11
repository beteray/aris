from pathlib import Path
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend import windows_runtime
from tools.check_tray_runtime import run_tray_runtime_checks


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_tray_runtime_checker_passes() -> None:
    failures = [item.to_dict() for item in run_tray_runtime_checks(PROJECT_ROOT) if not item.passed]
    assert failures == []


def test_tray_importable() -> None:
    from jarvis.gui.tray_agent import TrayAgent
    assert TrayAgent is not None


def test_tray_status_capability(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    aris = runtime.aris_core()

    res = aris.execute_capability("runtime.tray_status")
    assert res["status"] in {"PARTIAL", "NOT_CONFIGURED"}
    assert "tray_available" in res["details"]["data"]


def test_open_tray_does_not_fake_success(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)

    result = runtime.handle_user_input("otwórz tray")

    assert result["capability_id"] == "runtime.open_tray"
    assert result["status"] in {"PARTIAL", "NOT_CONFIGURED"}
    assert result["details"]["data"]["tray_opened"] is False


def test_runtime_state_changes_stay_broker_gated(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)

    for command in ["uruchom backend", "zatrzymaj backend", "zrestartuj backend", "włącz autostart", "wyłącz autostart"]:
        result = runtime.handle_user_input(command)
        assert result["status"] in {"FAILED", "NEEDS_CONFIRMATION"}


def test_runtime_commands_route_to_expected_capabilities(tmp_path: Path, monkeypatch) -> None:
    runtime = create_runtime(tmp_path)
    monkeypatch.setattr(
        windows_runtime,
        "open_logs_folder",
        lambda: {"status": "OK", "message": "Test stub; no external app launched."},
    )
    expected = {
        "pokaż status runtime": "runtime.status",
        "czy Aris działa w tle?": "runtime.status",
        "czy Aris startuje z Windowsem?": "runtime.autostart_status",
        "otwórz logi": "runtime.open_logs",
        "emergency stop": "core.stop",
    }

    for command, capability_id in expected.items():
        assert runtime.handle_user_input(command)["capability_id"] == capability_id
