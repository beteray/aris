from __future__ import annotations

from jarvis.backend.config import JarvisConfig
from jarvis.connectors.app_connector_base import AppConnectorDefinition, ApplicationConnector


class GameLauncherConnector(ApplicationConnector):
    def __init__(self, config: JarvisConfig) -> None:
        definition = AppConnectorDefinition.from_config(
            connector_id="game_launcher",
            display_name="Game Launcher",
            data=config.app_connector_config("game_launcher"),
        )
        super().__init__(definition, config)
