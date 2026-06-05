from __future__ import annotations

from jarvis.backend.config import JarvisConfig
from jarvis.connectors.app_connector_base import AppConnectorDefinition, ApplicationConnector


class SpotifyConnector(ApplicationConnector):
    def __init__(self, config: JarvisConfig) -> None:
        definition = AppConnectorDefinition.from_config(
            connector_id="spotify",
            display_name="Spotify",
            data=config.app_connector_config("spotify"),
        )
        super().__init__(definition, config)
