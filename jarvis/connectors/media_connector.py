from __future__ import annotations

import urllib.parse
from typing import Any

from jarvis.backend.config import JarvisConfig
from jarvis.connectors.app_connector_base import AppConnectorDefinition, ApplicationConnector


class MediaConnector(ApplicationConnector):
    def __init__(self, config: JarvisConfig) -> None:
        defaults = {
            "display_name": "Media",
            "aliases": ["media", "music", "muzyka"],
            "category": "media",
            "capabilities": ["status", "search"],
            "risk_levels": {"status": "READ_ONLY", "search": "LOW_RISK"},
            "verification": {"search": "search_url_generated"},
            "fallbacks": ["web search URL"],
            "limitations": ["Playback control is not implemented without a configured media app connector."],
        }
        defaults.update(config.app_connector_config("media"))
        definition = AppConnectorDefinition.from_config("media", "Media", defaults)
        super().__init__(definition, config)

    def search(self, query: str) -> dict[str, Any]:
        clean = query.strip()
        if not clean:
            raise ValueError("Search query cannot be empty.")
        encoded = urllib.parse.quote(clean)
        return {
            "connector_id": self.connector_id,
            "query": clean,
            "search_url": f"https://www.youtube.com/results?search_query={encoded}",
            "capability_status": "PARTIAL",
            "playback_started": False,
            "verified": True,
            "message": "Media search fallback prepared. Playback is not claimed.",
        }
