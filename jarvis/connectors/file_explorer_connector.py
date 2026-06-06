from __future__ import annotations

from jarvis.backend.config import JarvisConfig
from jarvis.connectors.app_connector_base import AppConnectorDefinition, ApplicationConnector


class FileExplorerConnector(ApplicationConnector):
    def __init__(self, config: JarvisConfig) -> None:
        defaults = {
            "display_name": "File Explorer",
            "aliases": ["explorer", "file explorer", "eksplorator"],
            "category": "files",
            "fallback_commands": ["explorer"],
            "process_names": ["explorer.exe"],
            "capabilities": ["status", "launch"],
            "risk_levels": {"status": "READ_ONLY", "launch": "LOW_RISK"},
            "verification": {"launch": "process_running_if_possible"},
            "fallbacks": ["Windows explorer command"],
            "limitations": ["Deep File Explorer UI automation is not claimed."],
        }
        defaults.update(config.app_connector_config("file_explorer"))
        definition = AppConnectorDefinition.from_config("file_explorer", "File Explorer", defaults)
        super().__init__(definition, config)
