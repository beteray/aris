from pathlib import Path

from tools.check_release import run_release_checks


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_release_acceptance_passes() -> None:
    failures = [check.to_dict() for check in run_release_checks(PROJECT_ROOT) if not check.passed]
    assert failures == []
