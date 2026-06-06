from pathlib import Path

from tools.check_setup import run_setup_checks


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_setup_acceptance_passes() -> None:
    failures = [item.to_dict() for item in run_setup_checks(PROJECT_ROOT) if not item.passed]
    assert failures == []
