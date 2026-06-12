from __future__ import annotations

import threading
from typing import Any

from PySide6.QtCore import QObject, QRunnable, Signal, Slot


class ChatWorkerSignals(QObject):
    stage = Signal(str, str, str)
    result = Signal(str, dict)
    error = Signal(str, str)
    finished = Signal(str)


class ChatRequestWorker(QRunnable):
    """Runs one Core request outside the Qt UI thread."""

    def __init__(self, runtime: Any, request_id: str, text: str) -> None:
        super().__init__()
        self.runtime = runtime
        self.request_id = request_id
        self.text = text
        self.signals = ChatWorkerSignals()
        self._cancelled = threading.Event()

    def cancel(self) -> None:
        self._cancelled.set()
        self.runtime.runtime_activity.cancel(self.request_id)

    @Slot()
    def run(self) -> None:
        try:
            self._stage("sending", "Wysyłam...")
            model_state = str(self.runtime.model_runtime.status().get("state", "COLD"))
            if model_state in {"CHECKING_SERVER", "STARTING_SERVER"}:
                self._stage("waiting_for_ollama", "Łączę z Ollama...")
            elif model_state in {"DISCOVERING_MODELS", "WARMING"}:
                self._stage("loading_model", "Model się wczytuje...")
            elif model_state in {"READY", "PARTIAL"}:
                self._stage("generating", "Generuję odpowiedź...")
            else:
                self._stage("thinking", "A.R.I.S. myśli...")
            result = self.runtime.handle_user_input(self.text, source="gui")
            visible = self.runtime.runtime_activity.finish(self.request_id, result)
            if visible and not self._cancelled.is_set():
                self.signals.result.emit(self.request_id, result)
        except Exception as exc:
            visible = self.runtime.runtime_activity.fail(self.request_id, str(exc))
            if visible and not self._cancelled.is_set():
                self.signals.error.emit(self.request_id, str(exc))
        finally:
            self.signals.finished.emit(self.request_id)

    def _stage(self, state: str, message: str) -> None:
        if self._cancelled.is_set():
            return
        if self.runtime.runtime_activity.set_stage(self.request_id, state, message):
            self.signals.stage.emit(self.request_id, state, message)
