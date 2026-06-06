from pathlib import Path

from tools.check_phase6 import PHASE6_TOOLS, run_phase6_checks


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_phase6_acceptance_core_checks_pass_without_previous_regression() -> None:
    results = run_phase6_checks(PROJECT_ROOT, include_previous=False)
    failures = [item.to_dict() for item in results if not item.passed]
    assert failures == []


def test_phase6_acceptance_tracks_required_tools() -> None:
    assert {
        "mode.gaming.plan",
        "mode.streaming.plan",
        "mode.focus.plan",
        "mode.school.plan",
        "routines.list",
        "routines.set_enabled",
        "routines.preview",
        "today.snapshot",
        "today.next_step",
    } == PHASE6_TOOLS
