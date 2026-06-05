from pathlib import Path

from tools.check_phase1 import PHASE1_TOOLS, run_phase1_checks


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_phase1_acceptance_core_checks_pass() -> None:
    results = run_phase1_checks(PROJECT_ROOT, live_ai=False, gui=False)
    failures = [item for item in results if not item.passed]
    assert failures == []


def test_phase1_acceptance_tracks_required_tools() -> None:
    assert {
        "system.status",
        "notes.create",
        "notes.list",
        "app.launch",
        "browser.open_url",
        "android.ntfy_send",
    } == PHASE1_TOOLS
