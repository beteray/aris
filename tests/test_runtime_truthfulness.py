from __future__ import annotations

from pathlib import Path
import time

from jarvis.backend.orchestrator import create_runtime
from jarvis.connectors.app_connector_base import ApplicationConnector


def _forbid_llm(runtime: object) -> None:
    def fail(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("Freeform LLM was called for a tool command.")

    runtime.ollama.generate = fail  # type: ignore[attr-defined,method-assign]


def test_disabled_smart_home_never_claims_success(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _forbid_llm(runtime)
    result = runtime.handle_chat("zgaś światło")

    assert result["routed_by"] == "deterministic_ncu"
    assert result["llm_called"] is False
    assert result["status"] == "PARTIAL"
    assert "Smart Home jest wyłączony albo nieskonfigurowany" in result["message"]
    assert "Zgaszone" not in result["message"]
    assert result["items"][0]["result"]["verification"]["executed"] is False


def test_setup_and_self_repair_route_to_real_tools(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _forbid_llm(runtime)

    setup = runtime.handle_chat("sprawdź czego brakuje")
    repair = runtime.handle_chat("napraw siebie")

    assert setup["items"][0]["result"]["tool_name"] == "setup.status"
    assert "Windows Update" not in setup["message"]
    assert "driver" not in setup["message"].lower()
    assert repair["items"][0]["result"]["tool_name"] == "self_repair.plan"
    assert repair["items"][0]["result"]["verification"]["will_execute"] is False
    assert "Niczego nie zmieniono" in repair["message"]


def test_status_is_useful_polish_summary_without_llm(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _forbid_llm(runtime)
    result = runtime.handle_chat("status")

    assert result["fast_path"] is True
    assert result["llm_called"] is False
    for label in ["Ollama:", "Modele:", "Głos:", "Android:", "Smart Home:", "Web:"]:
        assert label in result["message"]
    assert result["message"] != "System status collected."


def test_unknown_action_is_guarded_from_freeform_llm(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _forbid_llm(runtime)
    result = runtime.handle_chat("sprawdź kompletnie nieznany moduł")

    assert result["status"] == "NO_ACTION"
    assert result["llm_called"] is False
    assert result["data"]["fake_success_guard"] is True
    assert not any(word in result["message"].lower() for word in ["gotowe", "zrobione", "otwieram", "uruchomiony", "zgaszam", "wysłałem"])


def test_required_commands_parse_to_deterministic_tools(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    expected = {
        "sprawdź czego brakuje": ["setup.status"],
        "napraw siebie": ["self_repair.plan"],
        "odpal Discorda i Spotify": ["app_connector.launch", "app_connector.launch"],
        "zgaś światło": ["smart_home.turn_off_light"],
        "skonfiguruj głos": ["setup.plan"],
        "sprawdź GPU AI": ["system.status"],
    }
    for command, tools in expected.items():
        assert [action.tool_name for action in runtime.ncu.parse(command).actions] == tools


def test_model_runtime_starts_cold_and_is_non_blocking(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    status = runtime.model_runtime.status()
    assert status["state"] == "COLD"
    assert status["background"] is True
    assert status["blocks_fast_path"] is False


def test_model_runtime_warms_only_fast_and_chat_models(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    warmed: list[str] = []
    runtime.ollama.is_running = lambda: True  # type: ignore[method-assign]
    runtime.ollama.get_available_model_names = lambda: [  # type: ignore[method-assign]
        runtime.config.ai_model_roles["FAST_COMMAND"],
        runtime.config.ai_model_roles["MAIN_CHAT"],
        runtime.config.ai_model_roles["VISION_SCREEN"],
    ]
    runtime.ollama.warm_model = lambda model: warmed.append(model) or {"working": True}  # type: ignore[method-assign]

    runtime.model_runtime.start_background()
    for _ in range(100):
        if runtime.model_runtime.status()["state"] != "WARMING":
            break
        time.sleep(0.01)

    assert runtime.model_runtime.status()["state"] == "READY"
    assert warmed == [
        runtime.config.ai_model_roles["FAST_COMMAND"],
        runtime.config.ai_model_roles["MAIN_CHAT"],
    ]
    assert runtime.config.ai_model_roles["VISION_SCREEN"] not in warmed


def test_app_launch_response_uses_verification_metadata(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")
    _forbid_llm(runtime)
    discord = runtime.connectors.get("discord")
    spotify = runtime.connectors.get("spotify")
    assert isinstance(discord, ApplicationConnector)
    assert isinstance(spotify, ApplicationConnector)

    discord.launch = lambda extra_args=None: {"verified": True, "verification_note": "process detected"}  # type: ignore[method-assign]
    spotify.launch = lambda extra_args=None: {"verified": False, "verification_note": "not detected"}  # type: ignore[method-assign]
    result = runtime.handle_chat("odpal Discorda i Spotify")

    assert [item["result"]["tool_name"] for item in result["items"]] == [
        "app_connector.launch",
        "app_connector.launch",
    ]
    assert "Discord jest otwarty" in result["message"]
    assert "nie mogę jeszcze potwierdzić okna" in result["message"]
