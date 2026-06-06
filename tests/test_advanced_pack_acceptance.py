from pathlib import Path

from tools.check_advanced_pack import ADVANCED_TOOLS, run_advanced_checks


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_advanced_pack_acceptance_passes() -> None:
    failures = [item.to_dict() for item in run_advanced_checks(PROJECT_ROOT) if not item.passed]
    assert failures == []


def test_advanced_pack_required_tools_are_tracked() -> None:
    assert "autopilot.execute" in ADVANCED_TOOLS
    assert "action_firewall.evaluate" in ADVANCED_TOOLS
    assert "setup.status" in ADVANCED_TOOLS
