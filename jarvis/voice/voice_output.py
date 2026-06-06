from __future__ import annotations

from jarvis.backend.status import FeatureStatus, HealthCheck


class VoiceOutputInterface:
    voice_modes = ["SHORT", "NORMAL", "DETAILED", "SILENT"]

    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name="voice_output",
            status=FeatureStatus.NOT_CONFIGURED,
            message="Local TTS engine is not configured.",
            details={
                "tts_config_status": FeatureStatus.NOT_CONFIGURED.value,
                "audio_device_status": FeatureStatus.NOT_CONFIGURED.value,
                "voice_modes": self.voice_modes,
                "limitations": ["Speech output is not synthesized until a local TTS engine is configured."],
            },
        )
