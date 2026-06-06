from __future__ import annotations

import urllib.parse
from typing import Any

from jarvis.backend.config import JarvisConfig
from jarvis.connectors.app_connector_base import AppConnectorDefinition, ApplicationConnector


class SpotifyConnector(ApplicationConnector):
    def __init__(self, config: JarvisConfig) -> None:
        defaults = {
            "aliases": ["spotek", "spotify", "music", "muzyka"],
            "category": "media",
            "capabilities": ["status", "launch", "search"],
            "risk_levels": {"status": "READ_ONLY", "launch": "LOW_RISK", "search": "LOW_RISK"},
            "verification": {"launch": "process_running_if_possible", "search": "search_url_generated"},
            "fallbacks": ["Spotify URI/search URL"],
            "limitations": [
                "Playback control is not claimed without a real Spotify API or verified local integration.",
                "Paid restrictions are not bypassed.",
            ],
        }
        defaults.update(config.app_connector_config("spotify"))
        definition = AppConnectorDefinition.from_config(
            connector_id="spotify",
            display_name="Spotify",
            data=defaults,
        )
        super().__init__(definition, config)

    def search(self, query: str) -> dict[str, Any]:
        clean = query.strip()
        if not clean:
            raise ValueError("Search query cannot be empty.")
        encoded = urllib.parse.quote(clean)
        return {
            "connector_id": self.connector_id,
            "query": clean,
            "spotify_uri": f"spotify:search:{encoded}",
            "search_url": f"https://open.spotify.com/search/{encoded}",
            "capability_status": "PARTIAL",
            "playback_started": False,
            "verified": True,
            "message": "Spotify search fallback prepared. Playback is not claimed.",
        }
