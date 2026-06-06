from __future__ import annotations

from jarvis.backend.status import FeatureStatus, HealthCheck


class VoiceInputInterface:
    voice_modes = ["SHORT", "NORMAL", "DETAILED", "SILENT"]

    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name="voice_input",
            status=FeatureStatus.NOT_CONFIGURED,
            message="Local STT engine is not configured.",
            details={
                "stt_config_status": FeatureStatus.NOT_CONFIGURED.value,
                "audio_device_status": FeatureStatus.NOT_CONFIGURED.value,
                "wake_word_status": FeatureStatus.NOT_CONFIGURED.value,
                "voice_modes": self.voice_modes,
                "interruption_handler_status": FeatureStatus.PARTIAL.value,
                "limitations": ["Text emergency-stop routing exists; live microphone/STT and wake word are not configured."],
            },
        )
