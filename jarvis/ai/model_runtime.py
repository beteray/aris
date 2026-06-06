from __future__ import annotations

import shutil
import subprocess
import sys
import threading
import time
from typing import Any
from urllib.parse import urlparse

from jarvis.ai.ollama_client import OllamaClient
from jarvis.backend.config import JarvisConfig
from jarvis.backend.process_utils import run_process


class ModelRuntimeService:
    """Non-blocking Ollama startup, warmup, and honest local runtime status."""

    def __init__(self, config: JarvisConfig, ollama: OllamaClient, logger: Any | None = None) -> None:
        self.config = config
        self.ollama = ollama
        self.logger = logger
        self._state = "COLD"
        self._message = "Warmup has not started."
        self._models: dict[str, str] = {}
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None

    def start_background(self) -> dict[str, Any]:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return self.status()
            self._state = "WARMING"
            self._message = "Checking Ollama and warming fast/chat models in the background."
            self._thread = threading.Thread(target=self._run, name="jarvis-ollama-warmup", daemon=True)
            self._thread.start()
        return self.status()

    def status(self) -> dict[str, Any]:
        with self._lock:
            state = self._state
            message = self._message
            models = dict(self._models)
        return {
            "state": state,
            "message": message,
            "models": models,
            "ollama_url": self.config.ollama_base_url,
            "gpu": self._gpu_status(),
            "background": True,
            "blocks_fast_path": False,
        }

    def _run(self) -> None:
        try:
            if not self.ollama.is_running() and not self._try_start_local_ollama():
                self._set_state("ERROR", "Ollama is offline. Start it with: ollama serve")
                return
            models = [
                self.config.ai_model_roles.get("FAST_COMMAND", ""),
                self.config.ai_model_roles.get("MAIN_CHAT", ""),
            ]
            installed = set(self.ollama.get_available_model_names())
            for model in dict.fromkeys(model for model in models if model):
                if model not in installed:
                    self._set_model(model, "MISSING_MODEL")
                    continue
                self._set_model(model, "WARMING")
                result = self.ollama.warm_model(model)
                self._set_model(model, "READY" if result.get("working") else "ERROR")
            states = set(self._models.values())
            if states and states <= {"READY"}:
                self._set_state("READY", "Fast-command and chat models are warm.")
            elif "READY" in states:
                self._set_state("READY", "At least one runtime model is warm; check per-model status.")
            else:
                self._set_state("ERROR", "No configured runtime model could be warmed.")
        except Exception as exc:
            self._set_state("ERROR", f"Background model warmup failed: {exc}")

    def _try_start_local_ollama(self) -> bool:
        parsed = urlparse(self.config.ollama_base_url)
        if parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
            return False
        executable = shutil.which("ollama")
        if not executable:
            return False
        creationflags = subprocess.CREATE_NO_WINDOW if sys.platform.startswith("win") else 0
        subprocess.Popen(
            [executable, "serve"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            creationflags=creationflags,
        )
        for _ in range(10):
            time.sleep(0.5)
            if self.ollama.is_running():
                return True
        return False

    def _gpu_status(self) -> dict[str, Any]:
        executable = shutil.which("nvidia-smi")
        if not executable:
            return {"status": "NOT_CONFIGURED", "message": "nvidia-smi is unavailable."}
        try:
            result = run_process(
                [
                    executable,
                    "--query-gpu=name,memory.total,memory.used,memory.free,utilization.gpu",
                    "--format=csv,noheader,nounits",
                ],
                timeout=3,
            )
        except Exception as exc:
            return {"status": "ERROR", "message": str(exc)}
        if result.returncode != 0 or not result.stdout.strip():
            return {"status": "ERROR", "message": result.stderr.strip() or "nvidia-smi failed."}
        parts = [part.strip() for part in result.stdout.splitlines()[0].split(",")]
        if len(parts) < 5:
            return {"status": "PARTIAL", "raw": result.stdout.strip()}
        return {
            "status": "WORKING",
            "name": parts[0],
            "vram_total_mib": _integer(parts[1]),
            "vram_used_mib": _integer(parts[2]),
            "vram_free_mib": _integer(parts[3]),
            "utilization_percent": _integer(parts[4]),
        }

    def _set_model(self, model: str, state: str) -> None:
        with self._lock:
            self._models[model] = state

    def _set_state(self, state: str, message: str) -> None:
        with self._lock:
            self._state = state
            self._message = message
        if self.logger is not None:
            self.logger.health({"event": "model_runtime_state", "state": state, "message": message})


def _integer(value: str) -> int | None:
    try:
        return int(value)
    except ValueError:
        return None
