from __future__ import annotations

from jarvis.backend.config import JarvisConfig
from jarvis.connectors.app_connector_base import AppConnectorDefinition, ApplicationConnector


class ObsConnector(ApplicationConnector):
    def __init__(self, config: JarvisConfig) -> None:
        defaults = {
            "aliases": ["obs", "obs studio"],
            "category": "streaming",
            "capabilities": ["status", "launch"],
            "risk_levels": {"status": "READ_ONLY", "launch": "LOW_RISK", "start_recording": "MEDIUM_RISK", "start_stream": "HIGH_RISK"},
            "confirmation": {"start_recording": "voice", "start_stream": "popup"},
            "verification": {"launch": "process_running_if_possible"},
            "fallbacks": ["configured executable", "PATH command"],
            "limitations": ["OBS WebSocket control is not implemented/configured; recording and streaming are not claimed."],
        }
        defaults.update(config.app_connector_config("obs"))
        definition = AppConnectorDefinition.from_config(
            connector_id="obs",
            display_name="OBS Studio",
            data=defaults,
        )
        super().__init__(definition, config)
