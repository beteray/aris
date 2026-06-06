from pathlib import Path

from tools.check_phase5 import PHASE5_TOOLS, run_phase5_checks


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_phase5_acceptance_core_checks_pass_without_previous_regression() -> None:
    results = run_phase5_checks(PROJECT_ROOT, include_previous=False)
    failures = [item.to_dict() for item in results if not item.passed]
    assert failures == []


def test_phase5_acceptance_tracks_required_tools() -> None:
    assert {
        "screen.status",
        "screen.active_window",
        "screen.screenshot_request",
        "screen.explain_visible_error",
        "browser.search",
        "browser.page_read",
        "browser.extract_links",
        "browser.research",
        "coding.project_info",
        "coding.read_logs",
        "coding.check_requirements",
        "coding.run_tests",
        "backup.create",
        "backup.restore",
    } == PHASE5_TOOLS
