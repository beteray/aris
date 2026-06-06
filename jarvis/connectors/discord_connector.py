from __future__ import annotations

from jarvis.backend.config import JarvisConfig
from jarvis.connectors.app_connector_base import AppConnectorDefinition, ApplicationConnector


class DiscordConnector(ApplicationConnector):
    def __init__(self, config: JarvisConfig) -> None:
        defaults = {
            "aliases": ["dc", "discord"],
            "category": "communication",
            "capabilities": ["status", "launch"],
            "risk_levels": {"status": "READ_ONLY", "launch": "LOW_RISK"},
            "verification": {"launch": "process_running_if_possible"},
            "fallbacks": ["configured executable", "PATH command"],
            "limitations": ["Message/channel control is not implemented without a real configured API integration."],
        }
        defaults.update(config.app_connector_config("discord"))
        definition = AppConnectorDefinition.from_config(
            connector_id="discord",
            display_name="Discord",
            data=defaults,
        )
        super().__init__(definition, config)
