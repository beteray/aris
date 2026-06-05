from __future__ import annotations

from jarvis.backend.config import JarvisConfig
from jarvis.connectors.app_connector_base import AppConnectorDefinition, ApplicationConnector


class DiscordConnector(ApplicationConnector):
    def __init__(self, config: JarvisConfig) -> None:
        definition = AppConnectorDefinition.from_config(
            connector_id="discord",
            display_name="Discord",
            data=config.app_connector_config("discord"),
        )
        super().__init__(definition, config)
