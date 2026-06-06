from pathlib import Path

from jarvis.backend.orchestrator import create_runtime
from tools.check_runtime_smoke import run_runtime_smoke


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_runtime_smoke_passes() -> None:
    failures = [item.to_dict() for item in run_runtime_smoke(PROJECT_ROOT) if not item.passed]
    assert failures == []


def test_fast_path_never_calls_llm(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)

    def fail(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("LLM called")

    runtime.ollama.generate = fail  # type: ignore[method-assign]
    for command in ["witam", "siema", "status", "stop", "anuluj", "dzięki"]:
        result = runtime.handle_chat(command)
        assert result["fast_path"] is True
        assert result["llm_called"] is False
        assert result["latency_ms"] >= 0


def test_setup_status_exposes_runtime_priorities(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    status = runtime.setup_assistant.status()
    required = {
        "ollama_server",
        "ollama_models",
        "default_chat_model",
        "coding_model",
        "fallback_model",
        "microphone",
        "output_audio",
        "smart_home",
        "android_bridge",
        "app_connectors",
    }
    assert required.issubset(status["components"])
    assert status["next_step"]
    assert [item["priority"] for item in status["recommendations"]] == sorted(
        item["priority"] for item in status["recommendations"]
    )
