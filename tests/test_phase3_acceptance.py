from pathlib import Path

from tools.check_phase3 import PHASE3_CONNECTORS, PHASE3_TOOLS, run_phase3_checks


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_phase3_acceptance_core_checks_pass_without_previous_regression() -> None:
    results = run_phase3_checks(PROJECT_ROOT, include_previous=False)
    failures = [item.to_dict() for item in results if not item.passed]
    assert failures == []


def test_phase3_acceptance_tracks_required_tools_and_connectors() -> None:
    assert {
        "android.status",
        "android.send_text",
        "android.syncthing_send_text",
        "android.send_file",
        "android.queue",
        "android.retry_queue",
        "android.adb_status",
        "android.kdeconnect_ping",
        "android.kdeconnect_share",
        "android.scrcpy_launch",
        "android.localsend_launch",
    } == PHASE3_TOOLS
    assert {
        "android_ntfy",
        "android_syncthing",
        "android_kde_connect",
        "android_adb",
        "android_scrcpy",
        "android_localsend",
    } == PHASE3_CONNECTORS
