from __future__ import annotations

from pathlib import Path

from jarvis.backend.action_types import ActionStatus
from jarvis.backend.orchestrator import create_runtime
from tools.check_searxng_setup import run_searxng_setup_checks


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_phase3c_setup_checker_passes() -> None:
    failures = [check.to_dict() for check in run_searxng_setup_checks(PROJECT_ROOT) if not check.passed]
    assert failures == []


def test_phase3c_capability_aliases_are_real_read_only_tools(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    expected = {
        "web.setup_searxng_help": ActionStatus.SUCCESS,
        "web.check_searxng": ActionStatus.NOT_CONFIGURED,
        "web.live_research_verify": ActionStatus.NOT_CONFIGURED,
        "web.provider_config_status": ActionStatus.NOT_CONFIGURED,
    }
    for tool_name, status in expected.items():
        tool = runtime.tools.get(tool_name)
        result = runtime.broker.execute(tool_name)
        assert tool is not None
        assert tool.risk.value == "READ_ONLY"
        assert result.status == status


def test_setup_request_never_changes_configuration(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    before = runtime.config.searxng_url
    result = runtime.aris_core().handle_user_input("ustaw provider researchu")
    data = result["details"]["data"]
    assert result["capability_id"] == "web.setup_searxng_help"
    assert data["will_execute"] is False
    assert data["changes_system"] is False
    assert runtime.config.searxng_url == before == ""
