from pathlib import Path

from tools.check_phase2 import PHASE2_HEALTH_CHECKS, PHASE2_TOOLS, run_phase2_checks


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_phase2_acceptance_core_checks_pass_without_phase1_regression() -> None:
    results = run_phase2_checks(PROJECT_ROOT, include_phase1=False)
    failures = [item.to_dict() for item in results if not item.passed]
    assert failures == []


def test_phase2_acceptance_tracks_required_tools_and_health() -> None:
    assert {
        "aliases.set",
        "aliases.list",
        "macros.set",
        "macros.list",
        "undo.last",
        "memory.correction",
    } == PHASE2_TOOLS
    assert {
        "ncu",
        "context_stack",
        "action_queue",
        "simulation_engine",
        "undo_manager",
        "aliases",
        "macros",
        "confirmation_popups",
    } == PHASE2_HEALTH_CHECKS
