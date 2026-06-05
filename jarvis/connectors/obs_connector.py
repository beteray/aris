from __future__ import annotations

from jarvis.backend.config import JarvisConfig
from jarvis.connectors.app_connector_base import AppConnectorDefinition, ApplicationConnector


class ObsConnector(ApplicationConnector):
    def __init__(self, config: JarvisConfig) -> None:
        definition = AppConnectorDefinition.from_config(
            connector_id="obs",
            display_name="OBS Studio",
            data=config.app_connector_config("obs"),
        )
        super().__init__(definition, config)
