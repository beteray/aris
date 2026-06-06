"""Optional, local-first smart home support through Home Assistant."""

from jarvis.smart_home.home_assistant_client import HomeAssistantClient
from jarvis.smart_home.smart_home_connector import SmartHomeConnector

__all__ = ["HomeAssistantClient", "SmartHomeConnector"]
