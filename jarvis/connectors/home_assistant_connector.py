from __future__ import annotations

from jarvis.backend.status import HealthCheck
from jarvis.connectors.base_connector import BaseConnector
from jarvis.smart_home.smart_home_connector import SmartHomeConnector


class HomeAssistantConnector(BaseConnector):
    connector_id = "home_assistant"
    display_name = "Home Assistant"
    aliases = ["home assistant", "smart home", "dom"]
    category = "smart_home"
    capabilities = ["status", "discover", "read_sensors", "control_lights", "activate_scenes", "brokered_control"]
    auth_required = True
    risk_levels = {
        "read_sensors": "READ_ONLY",
        "control_lights": "LOW_RISK",
        "control_switches": "MEDIUM_RISK",
        "locks_alarms_cameras": "HIGH_RISK",
    }
    confirmation = {
        "control_switches": "voice",
        "locks_alarms_cameras": "popup",
    }
    verification = {"control": "Home Assistant state read after service call"}
    fallbacks = []
    limitations = [
        "Requires a reachable Home Assistant REST API and securely stored token.",
        "Camera streams and automatic lock/alarm control are not exposed.",
    ]

    def __init__(self, service: SmartHomeConnector) -> None:
        self.service = service

    def health_check(self) -> HealthCheck:
        return self.service.health_check()
