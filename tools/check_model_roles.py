from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


def _project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _load_runtime() -> Any:
    root = _project_root()
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from jarvis.backend.orchestrator import create_runtime

    return create_runtime(root)


def _print_json(title: str, payload: dict[str, Any]) -> None:
    print(f"\n{title}")
    print(json.dumps(payload, indent=2, ensure_ascii=False))


def main() -> int:
    runtime = _load_runtime()
    model_status = runtime.model_registry.get_status()

    print("Jarvis model roles")
    print(f"Ollama: {'running' if model_status['ollama_running'] else 'offline'} at {model_status['ollama_base_url']}")
    print("Installed models:")
    for model in model_status["installed_models"]:
        print(f"- {model}")

    print("\nConfigured roles:")
    for role in model_status["role_statuses"]:
        selected = role.get("selected_model") or "-"
        fallback = role.get("fallback_model") or "-"
        print(
            f"- {role['role']}: configured={role['configured_model']} "
            f"installed={role['installed']} selected={selected} fallback={fallback} status={role['status']}"
        )

    main_chat = runtime.model_registry.test_role("MAIN_CHAT")
    _print_json("MAIN_CHAT tiny generation", main_chat)

    fast_command = runtime.classify_fast_command("odpal discorda")
    _print_json("FAST_COMMAND classification", fast_command)

    embedding = runtime.embedding_client.embed_text("Jarvis embedding smoke test")
    embedding_payload = embedding.to_dict()
    embedding_data = embedding_payload.get("data", {})
    if isinstance(embedding_data, dict) and isinstance(embedding_data.get("embedding"), list):
        embedding_data["embedding"] = f"<{len(embedding_data['embedding'])} floats>"
    _print_json("MEMORY_EMBEDDING availability", embedding_payload)

    vision = runtime.vision_smoke.health_status()
    _print_json("VISION_SCREEN status", vision)

    workflows = runtime.ai_workflow_status()
    _print_json("Workflow summary", workflows)

    if not model_status["ollama_running"]:
        return 1
    if main_chat.get("status") != "WORKING":
        return 1
    if fast_command.get("status") != "WORKING":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
