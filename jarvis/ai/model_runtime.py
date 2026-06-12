from __future__ import annotations

import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

from jarvis.ai.ollama_client import OllamaClient
from jarvis.backend.config import JarvisConfig
from jarvis.backend.process_utils import run_process
from jarvis.backend.status import FeatureStatus, HealthCheck


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ModelRuntimeService:
    """Background-only Ollama startup and installed-model warmup manager."""

    def __init__(self, config: JarvisConfig, ollama: OllamaClient, logger: Any | None = None) -> None:
        self.config = config
        self.ollama = ollama
        self.logger = logger
        self._state = "COLD"
        self._message = "Ollama startup and warmup have not started."
        self._models: dict[str, str] = {}
        self._server_status = FeatureStatus.NOT_CONFIGURED.value
        self._warmup_state = "pending"
        self._last_error = ""
        self._started_at: str | None = None
        self._completed_at: str | None = None
        self._last_duration_ms: float | None = None
        self._gpu: dict[str, Any] = {"status": "NOT_CHECKED", "message": "GPU detection runs in the background."}
        self._ollama_executable = shutil.which("ollama")
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None

    def start_background(self, force: bool = False) -> dict[str, Any]:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return self._status_locked()
            if not force and self._state == "READY":
                return self._status_locked()
            self._state = "CHECKING_SERVER"
            self._warmup_state = "pending"
            self._message = "Checking Ollama in the background."
            self._last_error = ""
            self._started_at = _now()
            self._completed_at = None
            self._thread = threading.Thread(target=self._run, name="aris-ollama-runtime", daemon=True)
            self._thread.start()
            return self._status_locked()

    def status(self) -> dict[str, Any]:
        """Return cached state only. This method must never perform network or subprocess work."""
        with self._lock:
            return self._status_locked()

    def wait_for_idle(self, timeout_seconds: float = 10.0) -> bool:
        """Testing/CLI helper. GUI code must not call this method."""
        with self._lock:
            thread = self._thread
        if thread is None:
            return True
        thread.join(max(0.0, timeout_seconds))
        return not thread.is_alive()

    def health_check(self) -> HealthCheck:
        status = self.status()
        state = status["state"]
        if state == "READY":
            feature = FeatureStatus.WORKING
        elif state == "ERROR":
            feature = FeatureStatus.ERROR
        elif state == "NOT_CONFIGURED":
            feature = FeatureStatus.NOT_CONFIGURED
        else:
            feature = FeatureStatus.PARTIAL
        return HealthCheck(name="model_runtime", status=feature, message=status["message"], details=status)

    def _status_locked(self) -> dict[str, Any]:
        return {
            "state": self._state,
            "message": self._message,
            "ollama_server": {
                "status": self._server_status,
                "url": self.config.ollama_base_url,
                "executable_detected": bool(self._ollama_executable),
                "executable": self._ollama_executable,
                "auto_start_local_only": True,
            },
            "models": dict(self._models),
            "warmup": {
                "state": self._warmup_state,
                "targets": [
                    model
                    for model in dict.fromkeys(
                        [
                            self.config.ai_model_roles.get("FAST_COMMAND", ""),
                            self.config.ai_model_roles.get("MAIN_CHAT", ""),
                        ]
                    )
                    if model
                ],
                "downloads_models": False,
            },
            "last_error": self._last_error,
            "started_at": self._started_at,
            "completed_at": self._completed_at,
            "last_duration_ms": self._last_duration_ms,
            "gpu": dict(self._gpu),
            "background": True,
            "thread_alive": bool(self._thread and self._thread.is_alive()),
            "blocks_fast_path": False,
            "blocks_gui": False,
        }

    def _run(self) -> None:
        started = time.perf_counter()
        try:
            self._set_gpu(self._detect_gpu())
            if not self.ollama.is_running():
                if not self._can_start_local_ollama():
                    if not self._ollama_executable:
                        self._finish(
                            "NOT_CONFIGURED",
                            "Ollama server is offline and the ollama executable was not found. Install Ollama or configure the executable on PATH.",
                            server_status=FeatureStatus.NOT_CONFIGURED.value,
                            warmup_state="failed",
                        )
                    else:
                        self._finish(
                            "NOT_CONFIGURED",
                            "Ollama server is offline. Automatic start is allowed only for a local configured URL.",
                            server_status=FeatureStatus.NOT_CONFIGURED.value,
                            warmup_state="failed",
                        )
                    return
                self._set_state("STARTING_SERVER", "Starting local ollama serve in the background.")
                started_server, error = self._start_local_ollama()
                if not started_server:
                    self._finish(
                        "ERROR",
                        f"Ollama server failed to start: {error}",
                        server_status=FeatureStatus.ERROR.value,
                        warmup_state="failed",
                        error=error,
                    )
                    return

            self._set_server_status(FeatureStatus.WORKING.value)
            self._set_state("DISCOVERING_MODELS", "Ollama is reachable. Detecting installed models.")
            installed = set(self.ollama.get_available_model_names())
            targets = [
                model
                for model in dict.fromkeys(
                    [
                        self.config.ai_model_roles.get("FAST_COMMAND", ""),
                        self.config.ai_model_roles.get("MAIN_CHAT", ""),
                    ]
                )
                if model
            ]
            if not targets:
                self._finish(
                    "NOT_CONFIGURED",
                    "No FAST_COMMAND or MAIN_CHAT model is configured.",
                    server_status=FeatureStatus.WORKING.value,
                    warmup_state="failed",
                )
                return

            self._set_warmup_state("running")
            for model in targets:
                if model not in installed:
                    self._set_model(model, "MISSING_MODEL")
                    continue
                self._set_state("WARMING", f"Warming installed model: {model}")
                self._set_model(model, "WARMING")
                result = self.ollama.warm_model(model)
                if result.get("working"):
                    self._set_model(model, "READY")
                else:
                    self._set_model(model, "ERROR")
                    self._set_last_error(str(result.get("message", "Model warmup failed.")))

            states = set(self.status()["models"].values())
            if states and states <= {"READY"}:
                self._finish(
                    "READY",
                    "Installed fast-command and chat models are warm.",
                    server_status=FeatureStatus.WORKING.value,
                    warmup_state="complete",
                )
            elif "READY" in states:
                self._finish(
                    "PARTIAL",
                    "At least one configured model is warm; inspect missing or failed model roles.",
                    server_status=FeatureStatus.WORKING.value,
                    warmup_state="complete",
                    error=self.status()["last_error"],
                )
            elif states and states <= {"MISSING_MODEL"}:
                self._finish(
                    "NOT_CONFIGURED",
                    "Ollama is reachable, but configured fast/chat models are not installed.",
                    server_status=FeatureStatus.WORKING.value,
                    warmup_state="failed",
                )
            else:
                self._finish(
                    "ERROR",
                    "No configured runtime model could be warmed.",
                    server_status=FeatureStatus.WORKING.value,
                    warmup_state="failed",
                    error=self.status()["last_error"] or "Model warmup failed.",
                )
        except Exception as exc:
            self._finish(
                "ERROR",
                f"Background Ollama runtime failed: {exc}",
                server_status=self.status()["ollama_server"]["status"],
                warmup_state="failed",
                error=str(exc),
            )
        finally:
            with self._lock:
                self._last_duration_ms = round((time.perf_counter() - started) * 1000, 3)
                self._completed_at = _now()

    def _can_start_local_ollama(self) -> bool:
        parsed = urlparse(self.config.ollama_base_url)
        return parsed.hostname in {"127.0.0.1", "localhost", "::1"} and bool(self._ollama_executable)

    def _start_local_ollama(self) -> tuple[bool, str]:
        executable = self._ollama_executable
        if not executable:
            return False, "ollama executable was not found"
        creationflags = subprocess.CREATE_NO_WINDOW if sys.platform.startswith("win") else 0
        try:
            subprocess.Popen(
                [executable, "serve"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                close_fds=True,
                creationflags=creationflags,
            )
        except OSError as exc:
            return False, str(exc)
        for _ in range(12):
            time.sleep(0.5)
            if self.ollama.is_running():
                self._log("ollama_server_started", {"executable": executable})
                return True, ""
        return False, "ollama serve did not become reachable within 6 seconds"

    def _detect_gpu(self) -> dict[str, Any]:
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

    def _set_state(self, state: str, message: str) -> None:
        with self._lock:
            self._state = state
            self._message = message
        self._log("model_runtime_state", {"state": state, "message": message})

    def _set_server_status(self, status: str) -> None:
        with self._lock:
            self._server_status = status

    def _set_warmup_state(self, state: str) -> None:
        with self._lock:
            self._warmup_state = state

    def _set_model(self, model: str, state: str) -> None:
        with self._lock:
            self._models[model] = state

    def _set_last_error(self, error: str) -> None:
        with self._lock:
            self._last_error = error

    def _set_gpu(self, status: dict[str, Any]) -> None:
        with self._lock:
            self._gpu = status

    def _finish(
        self,
        state: str,
        message: str,
        *,
        server_status: str,
        warmup_state: str,
        error: str = "",
    ) -> None:
        with self._lock:
            self._state = state
            self._message = message
            self._server_status = server_status
            self._warmup_state = warmup_state
            self._last_error = error
        self._log("model_runtime_finished", {"state": state, "message": message, "error": error})

    def _log(self, event: str, payload: dict[str, Any]) -> None:
        if self.logger is not None:
            self.logger.health({"event": event, **payload})


def _integer(value: str) -> int | None:
    try:
        return int(value)
    except ValueError:
        return None
