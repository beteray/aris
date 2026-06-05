from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from typing import Any


BASE_URL = "http://127.0.0.1:11434"
MAIN_MODEL = "qwen3:8b"
RECOMMENDED_MODELS = [
    "qwen3-vl:8b-instruct",
    "gemma3:4b",
    "qwen3-embedding:0.6b",
    "qwen3:8b",
    "qwen2.5:7b",
]
OFFLINE_MESSAGE = "Ollama is not running. Start Ollama or run: ollama serve."


def request_json(method: str, path: str, payload: dict[str, Any] | None = None, timeout: int = 10) -> dict[str, Any]:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=body,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = json.loads(response.read().decode("utf-8"))
    if not isinstance(data, dict):
        raise RuntimeError("Unexpected Ollama response shape.")
    return data


def main() -> int:
    try:
        tags = request_json("GET", "/api/tags")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        print(OFFLINE_MESSAGE)
        print(f"Technical: {exc}")
        return 1

    models = tags.get("models", [])
    names = []
    if isinstance(models, list):
        for item in models:
            if isinstance(item, dict):
                value = str(item.get("name") or item.get("model") or "").strip()
                if value:
                    names.append(value)
    print("Installed Ollama models:")
    for name in sorted(names):
        print(f"- {name}")
    missing = [model for model in RECOMMENDED_MODELS if model not in names]
    if missing:
        print("Missing recommended Phase 1.9 role models:")
        for model in missing:
            print(f"- {model}")

    if MAIN_MODEL not in names:
        print(f"Main model missing: {MAIN_MODEL}")
        print(f"Run: ollama pull {MAIN_MODEL}")
        return 0

    try:
        result = request_json(
            "POST",
            "/api/generate",
            {"model": MAIN_MODEL, "prompt": "Respond with one short word: OK", "stream": False},
            timeout=120,
        )
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        print(f"Ollama is reachable, but generation failed for {MAIN_MODEL}.")
        print(f"Technical: {exc}")
        return 0

    response = str(result.get("response", "")).strip()
    print(f"Generation test with {MAIN_MODEL}: {response or 'empty response'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
