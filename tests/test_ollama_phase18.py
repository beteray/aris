from __future__ import annotations

import urllib.error
from pathlib import Path
from typing import Any

from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.status import FeatureStatus
from tools import check_ollama


def _mock_ollama(runtime: Any, models: list[str], response: str = "dzialam") -> None:
    def fake_request(method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        if path == "/api/tags":
            return {"models": [{"name": model} for model in models]}
        if path == "/api/generate":
            return {
                "response": response,
                "thinking": "hidden chain of thought",
                "context": [1, 2, 3],
                "done": True,
                "model": payload.get("model") if payload else "",
            }
        raise RuntimeError(f"unexpected path: {path}")

    runtime.ollama._request_json = fake_request


def test_list_models_parses_tags_response(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _mock_ollama(runtime, ["qwen3:8b", "gemma3:4b"])

    assert runtime.ollama.get_available_model_names() == ["gemma3:4b", "qwen3:8b"]
    assert runtime.ollama.list_models()[0]["name"] == "qwen3:8b"


def test_has_model_works(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _mock_ollama(runtime, ["qwen3:8b"])

    assert runtime.ollama.has_model("qwen3:8b") is True
    assert runtime.ollama.has_model("missing:1b") is False


def test_missing_model_returns_not_configured(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _mock_ollama(runtime, ["qwen2.5:7b"])

    result = runtime.ollama.generate("hello", model="qwen3:8b")

    assert result.status == FeatureStatus.NOT_CONFIGURED
    assert "not installed" in result.message


def test_generate_returns_response_only_and_hides_thinking(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _mock_ollama(runtime, ["qwen3:8b"], response="Jedno zdanie.")

    result = runtime.ollama.generate("Powiedz jedno zdanie", model="qwen3:8b")

    assert result.status == FeatureStatus.WORKING
    assert result.message == "Jedno zdanie."
    assert "thinking" not in result.data
    assert "context" not in result.data


def test_router_selects_main_chat_for_chat(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _mock_ollama(runtime, ["qwen3:8b"])

    route = runtime.model_router.route("chat")

    assert route.role == "MAIN_CHAT"
    assert route.selected_model == "qwen3:8b"


def test_router_selects_memory_embedding_role(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _mock_ollama(runtime, ["qwen3-embedding:0.6b"])

    route = runtime.model_router.route("memory_embedding")

    assert route.role == "MEMORY_EMBEDDING"
    assert route.selected_model == "qwen3-embedding:0.6b"


def test_router_falls_back_if_fast_model_missing(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _mock_ollama(runtime, ["qwen3:8b"])

    route = runtime.model_router.route("simple_command")

    assert route.role == "FAST_COMMAND"
    assert route.selected_model == "qwen3:8b"
    assert route.used_fallback is True


def test_health_includes_ollama_model_statuses(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _mock_ollama(runtime, ["qwen3:8b", "gemma3:4b", "qwen3-embedding:0.6b"])

    report = runtime.health_monitor.run_checks().to_dict()
    checks = {check["name"]: check for check in report["checks"]}

    assert "ollama_models" in checks
    details = checks["ollama_models"]["details"]
    assert details["ollama_running"] is True
    assert details["configured_main_model"] == "qwen3:8b"
    assert details["main_model_installed"] is True
    assert isinstance(details["role_statuses"], list)


def test_check_ollama_handles_offline_gracefully(monkeypatch: Any, capsys: Any) -> None:
    def offline(_method: str, _path: str, _payload: dict[str, Any] | None = None) -> dict[str, Any]:
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(check_ollama, "request_json", offline)

    exit_code = check_ollama.main()
    output = capsys.readouterr().out

    assert exit_code == 1
    assert "Ollama is not running" in output
