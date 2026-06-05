from __future__ import annotations

from jarvis.backend.status import FeatureStatus, HealthCheck


class VoiceOutputInterface:
    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name="voice_output",
            status=FeatureStatus.NOT_CONFIGURED,
            message="Local TTS engine is not configured in Phase 1.",
        )
