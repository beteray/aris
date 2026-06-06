from __future__ import annotations

from jarvis.backend.config import JarvisConfig
from jarvis.backend.status import FeatureStatus, HealthCheck
from jarvis.connectors.base_connector import BaseConnector


class WindowsSettingsConnector(BaseConnector):
    connector_id = "windows_settings"
    display_name = "Windows Settings"
    aliases = ["settings", "ustawienia", "windows settings"]
    category = "system"
    capabilities = ["status"]
    risk_levels = {"status": "READ_ONLY", "open_settings_uri": "MEDIUM_RISK"}
    confirmation = {"open_settings_uri": "voice"}
    verification = {"status": "metadata_only"}
    fallbacks = ["Windows ms-settings URI, not executed by default"]
    limitations = ["Changing Windows settings is not implemented. Settings URI launch is not enabled by default."]

    def __init__(self, config: JarvisConfig) -> None:
        self.config = config

    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name=self.connector_id,
            status=FeatureStatus.PARTIAL,
            message="Windows Settings connector exposes metadata only; settings changes are not implemented.",
            details={"metadata": self.metadata()},
        )
