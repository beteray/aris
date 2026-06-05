from __future__ import annotations

from jarvis.backend.action_broker import ActionBroker


STOP_COMMANDS = {"stop", "jarvis stop", "jarvis zatrzymaj", "zatrzymaj"}


class VoiceCommandRouter:
    def __init__(self, broker: ActionBroker) -> None:
        self.broker = broker

    def route_text(self, text: str) -> dict[str, object]:
        normalized = " ".join(text.strip().lower().split())
        if normalized in STOP_COMMANDS:
            return self.broker.trigger_emergency_stop(source="voice_text").to_dict()
        return {
            "status": "NOT_CONFIGURED",
            "message": "Full voice command routing starts in Phase 2.",
        }
