from __future__ import annotations

import threading
import time
import uuid
from typing import Any

from jarvis.backend.status import FeatureStatus, HealthCheck


class RuntimeActivity:
    """Thread-safe, cached request state used by the GUI and diagnostics."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._active: dict[str, Any] | None = None
        self._last: dict[str, Any] = {
            "state": "idle",
            "last_response_latency_ms": None,
            "last_llm_called": False,
            "last_fast_path": False,
            "last_error": "",
        }

    def begin(self, command: str, source: str, request_id: str | None = None) -> str:
        identifier = request_id or str(uuid.uuid4())
        now = time.time()
        with self._lock:
            self._active = {
                "request_id": identifier,
                "command": command,
                "source": source,
                "state": "sending",
                "stage_message": "Wysyłam...",
                "started_at": now,
                "cancel_requested": False,
                "actual_transport_cancelled": False,
                "ignore_late_result": False,
            }
        return identifier

    def set_stage(self, request_id: str, state: str, message: str) -> bool:
        with self._lock:
            if self._active is None or self._active.get("request_id") != request_id:
                return False
            if self._active.get("cancel_requested"):
                return False
            self._active["state"] = state
            self._active["stage_message"] = message
            return True

    def cancel(self, request_id: str | None = None) -> dict[str, Any]:
        with self._lock:
            if self._active is None:
                return {
                    "status": "CANCELLED",
                    "message": "Brak aktywnego żądania.",
                    "data": {"active_request": None, "actual_transport_cancelled": False},
                }
            if request_id is not None and self._active.get("request_id") != request_id:
                return {
                    "status": "FAILED",
                    "message": "Id aktywnego żądania nie pasuje.",
                    "data": {"active_request": dict(self._active)},
                }
            self._active["state"] = "cancelled"
            self._active["stage_message"] = "Anulowano oczekiwanie."
            self._active["cancel_requested"] = True
            self._active["ignore_late_result"] = True
            self._last = {
                **self._last,
                "state": "cancelled",
                "last_error": "",
                "cancelled_request_id": self._active["request_id"],
                "actual_transport_cancelled": False,
            }
            return {
                "status": "CANCELLED",
                "message": "Anulowano oczekiwanie na odpowiedź. Trwające żądanie transportowe może zakończyć się w tle.",
                "data": {
                    "active_request": dict(self._active),
                    "actual_transport_cancelled": False,
                    "late_result_will_be_ignored": True,
                },
            }

    def finish(self, request_id: str, result: dict[str, Any]) -> bool:
        finished_at = time.time()
        with self._lock:
            if self._active is None or self._active.get("request_id") != request_id:
                return False
            active = dict(self._active)
            latency_ms = round((finished_at - float(active["started_at"])) * 1000, 3)
            ignored = bool(active.get("ignore_late_result"))
            status = str(result.get("status", "FAILED"))
            details = result.get("details", {})
            performance = result.get("performance", {})
            if isinstance(details, dict) and isinstance(details.get("performance"), dict):
                performance = details["performance"]
            fast_path = bool(result.get("fast_path") or (isinstance(details, dict) and details.get("fast_path")))
            llm_called = bool(result.get("llm_called"))
            if isinstance(details, dict) and "llm_called" in details:
                llm_called = bool(details["llm_called"])
            if isinstance(performance, dict) and "fast_path_hit" in performance:
                fast_path = bool(performance["fast_path_hit"])
            completed_statuses = {"OK", "PARTIAL", "NOT_CONFIGURED", "UNSUPPORTED", "CANCELLED"}
            self._last = {
                "state": "cancelled" if ignored else "completed" if status in completed_statuses else "failed",
                "request_id": request_id,
                "status": "CANCELLED" if ignored else status,
                "last_response_latency_ms": latency_ms,
                "last_llm_called": llm_called,
                "last_fast_path": fast_path,
                "last_error": "" if status in {"OK", "PARTIAL", "NOT_CONFIGURED", "CANCELLED"} else str(result.get("message", "")),
                "late_result_ignored": ignored,
                "finished_at": finished_at,
            }
            self._active = None
            return not ignored

    def fail(self, request_id: str, error: str) -> bool:
        return self.finish(request_id, {"status": "FAILED", "message": error})

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "gui_responsiveness": FeatureStatus.WORKING.value,
                "active_request": dict(self._active) if self._active is not None else None,
                "active_request_state": self._active.get("state", "idle") if self._active else "idle",
                "last_request": dict(self._last),
                "true_transport_cancellation": FeatureStatus.PARTIAL.value,
                "late_results_ignored_after_cancel": True,
            }

    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name="gui_responsiveness",
            status=FeatureStatus.WORKING,
            message="GUI chat requests use a background worker; transport cancellation remains partial.",
            details=self.status(),
        )
