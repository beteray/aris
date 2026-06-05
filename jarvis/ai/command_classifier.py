from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from jarvis.ai.model_router import ModelRouter
from jarvis.ai.ollama_client import OllamaClient
from jarvis.backend.status import FeatureStatus


VALID_COMMAND_TYPES = {"open_app", "save_note", "send_android", "search_web", "ask_chat", "unknown"}


@dataclass(frozen=True)
class CommandClassification:
    status: FeatureStatus
    command_type: str
    confidence: float
    needs_full_ncu: bool
    reason_short: str
    model: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status.value,
            "command_type": self.command_type,
            "confidence": self.confidence,
            "needs_full_ncu": self.needs_full_ncu,
            "reason_short": self.reason_short,
            "model": self.model,
        }


class CommandClassifier:
    def __init__(self, router: ModelRouter, ollama: OllamaClient, low_confidence_threshold: float = 0.65) -> None:
        self.router = router
        self.ollama = ollama
        self.low_confidence_threshold = low_confidence_threshold
        self.last_result: dict[str, Any] = {"status": "NOT_RUN"}

    def classify(self, command: str) -> CommandClassification:
        route = self.router.route("simple_command")
        if route.selected_model is None:
            result = CommandClassification(
                status=route.status,
                command_type="unknown",
                confidence=0.0,
                needs_full_ncu=True,
                reason_short=route.message,
                model=None,
            )
            self.last_result = result.to_dict()
            return result

        prompt = (
            "Classify this Jarvis command. Return JSON only with keys: "
            "command_type, confidence, needs_full_ncu, reason_short. "
            "Allowed command_type values: open_app, save_note, send_android, search_web, ask_chat, unknown.\n"
            f"Command: {command.strip()}"
        )
        response = self.ollama.generate_json(
            prompt,
            schema_hint={
                "command_type": "open_app | save_note | send_android | search_web | ask_chat | unknown",
                "confidence": 0.0,
                "needs_full_ncu": True,
                "reason_short": "short reason",
            },
            model=route.selected_model,
        )
        if response.status != FeatureStatus.WORKING:
            result = CommandClassification(
                status=response.status,
                command_type="unknown",
                confidence=0.0,
                needs_full_ncu=True,
                reason_short=response.message,
                model=route.selected_model,
            )
            self.last_result = result.to_dict()
            return result

        payload = response.data.get("json", {})
        if not isinstance(payload, dict):
            payload = {}
        command_type = str(payload.get("command_type", "unknown")).strip()
        if command_type not in VALID_COMMAND_TYPES:
            command_type = "unknown"
        try:
            confidence = max(0.0, min(float(payload.get("confidence", 0.0)), 1.0))
        except (TypeError, ValueError):
            confidence = 0.0
        needs_full_ncu = confidence < self.low_confidence_threshold or command_type == "unknown"
        result = CommandClassification(
            status=FeatureStatus.WORKING,
            command_type=command_type,
            confidence=confidence,
            needs_full_ncu=needs_full_ncu,
            reason_short=str(payload.get("reason_short", "")).strip()[:240],
            model=route.selected_model,
        )
        self.last_result = result.to_dict()
        return result

    def health_status(self) -> dict[str, Any]:
        route = self.router.route("simple_command")
        status = FeatureStatus.WORKING if route.selected_model else route.status
        return {
            "status": status.value,
            "role": route.role,
            "configured_model": route.configured_model,
            "selected_model": route.selected_model,
            "fallback_model": route.fallback_model,
            "last_result": self.last_result,
            "message": "FAST_COMMAND classifier is available." if route.selected_model else route.message,
        }
