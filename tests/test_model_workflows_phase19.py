from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jarvis.ai.llm_client import ChatResponse
from jarvis.backend import server
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.status import FeatureStatus
from tools import check_vision_model


def _mock_ollama(runtime: Any, models: list[str], response: str = "widoczna odpowiedz") -> None:
    def fake_request(method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        if path == "/api/tags":
            return {"models": [{"name": model} for model in models]}
        if path == "/api/generate":
            if payload and payload.get("images"):
                return {
                    "response": "krotki opis obrazu",
                    "thinking": "hidden vision thought",
                    "context": [9, 9],
                    "done": True,
                    "model": payload.get("model", ""),
                }
            return {
                "response": response,
                "thinking": "hidden chain of thought",
                "context": [1, 2, 3],
                "done": True,
                "model": payload.get("model") if payload else "",
            }
        if path == "/api/embed":
            text = str((payload or {}).get("input", "")).lower()
            vector = [1.0, 0.0] if "spicy" in text else [0.0, 1.0]
            return {"embeddings": [vector], "model": (payload or {}).get("model", "")}
        raise RuntimeError(f"unexpected path: {path}")

    runtime.ollama._request_json = fake_request


def test_router_selects_fast_command_model(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _mock_ollama(runtime, ["gemma3:4b", "qwen3:8b"])

    route = runtime.model_router.route("simple_command")

    assert route.role == "FAST_COMMAND"
    assert route.selected_model == "gemma3:4b"


def test_classifier_returns_expected_command_types(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _mock_ollama(runtime, ["gemma3:4b"])
    examples = {
        "odpal discorda": "open_app",
        "zapisz to": "save_note",
        "wyslij to na telefon": "send_android",
        "co dzisiaj nowego?": "search_web",
        "kim jestes?": "ask_chat",
    }

    def fake_generate_json(prompt: str, schema_hint: Any = None, model: str | None = None) -> ChatResponse:
        command_type = "unknown"
        for text, expected in examples.items():
            if text in prompt:
                command_type = expected
                break
        payload = {
            "command_type": command_type,
            "confidence": 0.91,
            "needs_full_ncu": False,
            "reason_short": "test classification",
        }
        return ChatResponse(FeatureStatus.WORKING, json.dumps(payload), {"json": payload, "model": model})

    runtime.ollama.generate_json = fake_generate_json

    for command, expected in examples.items():
        result = runtime.command_classifier.classify(command)
        assert result.status == FeatureStatus.WORKING
        assert result.command_type == expected
        assert result.needs_full_ncu is False
        assert result.model == "gemma3:4b"


def test_classifier_low_confidence_passes_to_ncu(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _mock_ollama(runtime, ["gemma3:4b"])

    def fake_generate_json(prompt: str, schema_hint: Any = None, model: str | None = None) -> ChatResponse:
        payload = {
            "command_type": "open_app",
            "confidence": 0.2,
            "needs_full_ncu": False,
            "reason_short": "too ambiguous",
        }
        return ChatResponse(FeatureStatus.WORKING, json.dumps(payload), {"json": payload, "model": model})

    runtime.ollama.generate_json = fake_generate_json

    result = runtime.command_classifier.classify("moze zrob cos z discordem")

    assert result.command_type == "open_app"
    assert result.confidence == 0.2
    assert result.needs_full_ncu is True


def test_embedding_missing_model_reports_not_configured(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _mock_ollama(runtime, ["qwen3:8b"])

    result = runtime.embedding_client.embed_text("co pamietasz o spicy")

    assert result.status == FeatureStatus.NOT_CONFIGURED
    assert "not installed" in result.message


def test_embedding_store_search_returns_best_match(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _mock_ollama(runtime, ["qwen3-embedding:0.6b"])
    spicy = runtime.memory.create_memory("preference", "Spicy project", "Spicy project notes", source="test")
    quiet = runtime.memory.create_memory("preference", "Quiet project", "Quiet project notes", source="test")

    spicy_result = runtime.embedding_client.store_memory_embedding(spicy.id, "spicy project notes")
    quiet_result = runtime.embedding_client.store_memory_embedding(quiet.id, "quiet focus notes")
    search = runtime.embedding_client.search_memory("co pamietasz o spicy?", limit=2)

    assert spicy_result.status == FeatureStatus.WORKING
    assert quiet_result.status == FeatureStatus.WORKING
    assert search.status == FeatureStatus.WORKING
    assert search.data["results"][0]["memory_id"] == spicy.id
    assert search.data["results"][0]["title"] == "Spicy project"


def test_memory_embed_endpoint_stores_existing_memory_content(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _mock_ollama(runtime, ["qwen3-embedding:0.6b"])
    memory = runtime.memory.create_memory("preference", "Spicy project", "spicy project notes", source="test")
    previous = server._runtime
    server._runtime = runtime
    try:
        payload = server.ai_memory_embed(server.MemoryEmbedRequest(memory_id=memory.id))
    finally:
        server._runtime = previous

    assert payload["status"] == "WORKING"
    with runtime.memory._connect() as connection:
        count = connection.execute("SELECT COUNT(*) FROM memory_embeddings").fetchone()[0]
    assert count == 1


def test_memory_delete_removes_stored_embedding(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _mock_ollama(runtime, ["qwen3-embedding:0.6b"])
    memory = runtime.memory.create_memory("preference", "Spicy project", "spicy project notes", source="test")
    runtime.embedding_client.store_memory_embedding(memory.id, memory.content)

    assert runtime.memory.delete_memory(memory.id) is True

    with runtime.memory._connect() as connection:
        count = connection.execute("SELECT COUNT(*) FROM memory_embeddings").fetchone()[0]
    assert count == 0


def test_secrets_are_not_embedded_or_stored(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _mock_ollama(runtime, ["qwen3-embedding:0.6b"])
    memory = runtime.memory.create_memory("preference", "Safe memory", "Safe content", source="test")

    result = runtime.embedding_client.store_memory_embedding(memory.id, "password=abc123")

    assert result.status == FeatureStatus.NOT_CONFIGURED
    with runtime.memory._connect() as connection:
        count = connection.execute("SELECT COUNT(*) FROM memory_embeddings").fetchone()[0]
    assert count == 0


def test_ai_chat_uses_main_model_and_hides_thinking(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _mock_ollama(runtime, ["qwen3:8b"], response="Tylko widoczna odpowiedz.")

    result = runtime.ai_chat("kim jestes?")

    assert result == {"status": "OK", "response": "Tylko widoczna odpowiedz.", "model": "qwen3:8b"}
    assert "thinking" not in result
    assert "context" not in result


def test_ai_chat_uses_fallback_when_main_missing(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _mock_ollama(runtime, ["qwen2.5:7b"], response="fallback ok")

    result = runtime.ai_chat("hej")

    assert result["status"] == "OK"
    assert result["model"] == "qwen2.5:7b"


def test_ai_chat_offline_error_is_clear(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)

    def offline(_method: str, _path: str, _payload: dict[str, Any] | None = None) -> dict[str, Any]:
        raise RuntimeError("offline")

    runtime.ollama._request_json = offline

    result = runtime.ai_chat("hej")

    assert result["status"] in {"ERROR", "NOT_CONFIGURED"}
    assert "Ollama is not running" in result["response"]


def test_ollama_timeout_is_reported_not_raised(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    calls = {"tags": 0}

    def timeout_generate(method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        if path == "/api/tags":
            calls["tags"] += 1
            return {"models": [{"name": "qwen3:8b"}]}
        if path == "/api/generate":
            raise RuntimeError("Ollama request timed out after 30 seconds.")
        raise RuntimeError(f"unexpected path: {path}")

    runtime.ollama._request_json = timeout_generate

    result = runtime.ollama.generate("hello", model="qwen3:8b")

    assert result.status == FeatureStatus.ERROR
    assert "timed out" in result.message


def test_ai_chat_endpoint_returns_response_only(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _mock_ollama(runtime, ["qwen3:8b"], response="endpoint ok")
    previous = server._runtime
    server._runtime = runtime
    try:
        payload = server.ai_chat(server.ChatRequest(message="hej"))
    finally:
        server._runtime = previous

    assert payload == {"status": "OK", "response": "endpoint ok", "model": "qwen3:8b"}


def test_health_includes_ai_workflow_statuses(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    _mock_ollama(runtime, ["qwen3:8b", "gemma3:4b", "qwen3-embedding:0.6b", "qwen3-vl:8b-instruct"])

    report = runtime.health_monitor.run_checks().to_dict()
    checks = {check["name"]: check for check in report["checks"]}

    assert "ai_model_workflows" in checks
    workflows = checks["ai_model_workflows"]["details"]["workflows"]
    assert workflows["MAIN_CHAT"]["status"] == "WORKING"
    assert workflows["FAST_COMMAND"]["status"] == "WORKING"
    assert workflows["MEMORY_EMBEDDING"]["status"] == "PARTIAL"
    assert workflows["VISION_SCREEN"]["status"] == "PARTIAL"


def test_vision_missing_partial_and_smoke_statuses(tmp_path: Path) -> None:
    missing_runtime = create_runtime(tmp_path / "missing")
    _mock_ollama(missing_runtime, ["qwen3:8b"])
    assert missing_runtime.vision_smoke.health_status()["status"] == "NOT_CONFIGURED"

    runtime = create_runtime(tmp_path / "installed")
    _mock_ollama(runtime, ["qwen3-vl:8b-instruct"])
    assert runtime.vision_smoke.health_status()["status"] == "PARTIAL"

    image_path = tmp_path / "test.png"
    image_path.write_bytes(b"\x89PNG\r\n\x1a\n")
    result = runtime.vision_smoke.describe_image(image_path)

    assert result.status == FeatureStatus.WORKING
    assert result.message == "krotki opis obrazu"
    assert runtime.vision_smoke.health_status()["status"] == "WORKING"


def test_vision_falls_back_to_chat_image_api(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)

    def fake_request(method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        if path == "/api/tags":
            return {"models": [{"name": "qwen3-vl:8b-instruct"}]}
        if path == "/api/generate":
            raise RuntimeError("HTTP 500 generate body")
        if path == "/api/chat":
            return {
                "message": {"role": "assistant", "content": "chat vision opis"},
                "thinking": "hidden",
                "context": [1, 2],
                "done": True,
            }
        raise RuntimeError(f"unexpected path: {path}")

    runtime.ollama._request_json = fake_request
    image_path = tmp_path / "test.png"
    image_path.write_bytes(b"\x89PNG\r\n\x1a\n")

    result = runtime.vision_smoke.describe_image(image_path)

    assert result.status == FeatureStatus.WORKING
    assert result.message == "chat vision opis"


def test_vision_script_builds_valid_png_bytes() -> None:
    png = check_vision_model._build_test_png()

    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert b"IHDR" in png
    assert b"IDAT" in png
    assert b"IEND" in png
