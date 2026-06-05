from __future__ import annotations

from jarvis.backend.status import FeatureStatus, HealthCheck


class VoiceInputInterface:
    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name="voice_input",
            status=FeatureStatus.NOT_CONFIGURED,
            message="Local STT engine is not configured in Phase 1.",
        )
