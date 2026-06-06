from pathlib import Path

from tools.check_phase7 import PHASE7_TOOLS, run_phase7_checks


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_phase7_acceptance_core_checks_pass_without_previous_regression() -> None:
    results = run_phase7_checks(PROJECT_ROOT, include_previous=False)
    failures = [item.to_dict() for item in results if not item.passed]
    assert failures == []


def test_phase7_acceptance_tracks_required_tools() -> None:
    assert {
        "voice.status",
        "plugins.list",
        "plugins.set_enabled",
        "plugins.health",
        "future_modes.status",
    } == PHASE7_TOOLS
