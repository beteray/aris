from pathlib import Path

from jarvis.backend.action_types import ActionStatus
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.status import FeatureStatus
from jarvis.smart_home.home_assistant_client import HomeAssistantClient, HomeAssistantResponse
from jarvis.smart_home.smart_home_config import SmartHomeConfigStore
from tools.check_smart_home import SMART_HOME_TOOLS, run_smart_home_checks


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_smart_home_checker_passes_offline() -> None:
    failures = [item.to_dict() for item in run_smart_home_checks(PROJECT_ROOT) if not item.passed]
    assert failures == []


def test_smart_home_tools_are_registered_and_default_is_honest(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    assert SMART_HOME_TOOLS.issubset(runtime.tools.names())
    assert runtime.smart_home.health_check().status == FeatureStatus.DISABLED
    result = runtime.broker.execute("smart_home.turn_off_light", args={"target": "swiatlo"})
    assert result.status == ActionStatus.BLOCKED


def test_smart_home_config_never_accepts_plaintext_token(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    try:
        runtime.smart_home.config_store.update(token="do-not-store")
    except ValueError:
        pass
    else:
        raise AssertionError("Plaintext smart home token was accepted.")
    text = (tmp_path / "data" / "smart_home_config.json").read_text(encoding="utf-8")
    assert "do-not-store" not in text


def test_home_assistant_client_reports_auth_and_missing_entity(tmp_path: Path) -> None:
    config = SmartHomeConfigStore(tmp_path / "smart_home_config.json")
    config.update(enabled=True, home_assistant_url="http://home-assistant")

    def auth_failed(*_args: object) -> HomeAssistantResponse:
        return HomeAssistantResponse(401, {"message": "Unauthorized"})

    client = HomeAssistantClient(config, lambda: "secure-token", transport=auth_failed)
    assert client.check_connection()["status"] == "AUTH_FAILED"

    def missing(*_args: object) -> HomeAssistantResponse:
        return HomeAssistantResponse(404, None)

    client = HomeAssistantClient(config, lambda: "secure-token", transport=missing)
    assert client.get_entity("light.missing")["status"] == "ERROR"


def test_home_assistant_client_reports_offline(tmp_path: Path) -> None:
    config = SmartHomeConfigStore(tmp_path / "smart_home_config.json")
    config.update(enabled=True, home_assistant_url="http://home-assistant")

    def offline(*_args: object) -> HomeAssistantResponse:
        raise TimeoutError("offline")

    client = HomeAssistantClient(config, lambda: "secure-token", transport=offline)
    assert client.check_connection()["status"] == "OFFLINE"
