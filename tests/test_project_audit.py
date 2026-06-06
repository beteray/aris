from pathlib import Path

from tools.audit_project import run_project_audit


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_project_audit_passes() -> None:
    failures = [item.to_dict() for item in run_project_audit(PROJECT_ROOT) if not item.passed]
    assert failures == []
