from __future__ import annotations

from jarvis.backend.config import JarvisConfig
from jarvis.connectors.app_connector_base import AppConnectorDefinition, ApplicationConnector


class GameLauncherConnector(ApplicationConnector):
    def __init__(self, config: JarvisConfig) -> None:
        defaults = {
            "aliases": ["game launcher", "launcher gier", "steam", "epic", "rockstar"],
            "category": "gaming",
            "capabilities": ["status", "launch"],
            "risk_levels": {"status": "READ_ONLY", "launch": "LOW_RISK"},
            "verification": {"launch": "process_running_if_possible"},
            "fallbacks": ["configured executable"],
            "limitations": ["Launching a specific game requires explicit configuration; process killing is not implemented."],
        }
        defaults.update(config.app_connector_config("game_launcher"))
        definition = AppConnectorDefinition.from_config(
            connector_id="game_launcher",
            display_name="Game Launcher",
            data=defaults,
        )
        super().__init__(definition, config)
