from pathlib import Path

from jarvis.backend.orchestrator import create_runtime
from jarvis.backend import windows_runtime
from tools.check_windows_runtime import run_windows_runtime_checks


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_windows_runtime_checker_passes() -> None:
    failures = [item.to_dict() for item in run_windows_runtime_checks(PROJECT_ROOT) if not item.passed]
    assert failures == []


def test_startup_folder_is_resolvable() -> None:
    folder = windows_runtime.get_startup_folder()
    assert isinstance(folder, Path)
    assert folder.name == "Startup"


def test_autostart_status_is_boolean() -> None:
    status = windows_runtime.autostart_status()
    assert isinstance(status, bool)


def test_enable_autostart_broker_gated(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("CONTROL")
    
    # Executing runtime.enable_autostart without confirmation must fail or return NEEDS_CONFIRMATION
    res = runtime.aris_core().execute_capability("runtime.enable_autostart", confirmed=False)
    assert res["status"] == "NEEDS_CONFIRMATION"
