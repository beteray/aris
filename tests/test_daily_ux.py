from pathlib import Path

from jarvis.backend.orchestrator import create_runtime
from tools.check_daily_ux import run_daily_ux_checks


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_daily_ux_checker_passes() -> None:
    failures = [item.to_dict() for item in run_daily_ux_checks(PROJECT_ROOT) if not item.passed]
    assert failures == []


def test_aris_identity_prefix_routes_daily_commands(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    assert runtime.handle_user_input("Aris, pokaż status.")["capability_id"] == "core.status"
    assert runtime.handle_user_input("A.R.I.S. co możesz zrobić?")["capability_id"] == "core.help"
    assert runtime.handle_user_input("Jarvis: sprawdź co nie działa.")["capability_id"] == "health.check"


def test_safe_repair_does_not_install_or_modify_config(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    result = runtime.handle_user_input("napraw co możesz")
    assert result["status"] in {"OK", "PARTIAL"}
    assert result["details"]["installed_packages"] is False
    assert result["details"]["modified_config"] is False
    assert result["details"]["deleted_user_files"] is False


def test_daily_status_filters_are_honest(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    working = runtime.handle_user_input("co działa?")
    missing = runtime.handle_user_input("co jest nieskonfigurowane?")
    assert set(working["details"]["groups"]) == {"OK"}
    assert set(missing["details"]["groups"]) == {"NOT_CONFIGURED"}
    assert all(item["status"] == "OK" for item in working["details"]["groups"]["OK"])
    assert all(item["status"] == "NOT_CONFIGURED" for item in missing["details"]["groups"]["NOT_CONFIGURED"])
