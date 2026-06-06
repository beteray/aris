from __future__ import annotations

from pathlib import Path

from jarvis.android.adb_bridge import AdbBridge
from jarvis.android.kde_connect_bridge import KdeConnectBridge
from jarvis.android.localsend_client import LocalSendClient
from jarvis.android.ntfy_client import NtfyClient
from jarvis.android.scrcpy_launcher import ScrcpyLauncher
from jarvis.android.syncthing_bridge import SyncthingBridge
from jarvis.backend.status import HealthCheck
from jarvis.backend.status import FeatureStatus
from jarvis.connectors.base_connector import BaseConnector


class AndroidConnector(BaseConnector):
    connector_id = "android"
    display_name = "Android"
    aliases = ["android", "telefon", "phone"]
    category = "android"
    capabilities = ["status", "send_text", "send_file", "show_screen"]
    risk_levels = {
        "status": "READ_ONLY",
        "send_text": "LOW_RISK",
        "send_file": "MEDIUM_RISK",
        "show_screen": "MEDIUM_RISK",
    }
    confirmation = {"send_file": "voice", "show_screen": "voice"}
    verification = {"status": "bridge_health_checks", "send_text": "provider_specific", "send_file": "provider_specific"}
    fallbacks = ["ntfy", "Syncthing", "KDE Connect", "ADB", "scrcpy", "LocalSend launcher"]
    limitations = ["No Android delivery is claimed unless one of the bridge providers is configured and verifies handoff."]

    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name=self.connector_id,
            status=FeatureStatus.PARTIAL,
            message="Android aggregate connector is available; bridge-specific status is reported by Android bridge connectors.",
            details={"metadata": self.metadata()},
        )


class AndroidNtfyConnector(BaseConnector):
    connector_id = "android_ntfy"
    display_name = "Android ntfy"
    aliases = ["ntfy", "android notification"]
    category = "android"
    capabilities = ["status", "send_notification"]
    limitations = ["Requires a configured ntfy topic."]

    def __init__(self, ntfy_client: NtfyClient) -> None:
        self.ntfy_client = ntfy_client

    def health_check(self) -> HealthCheck:
        return self.ntfy_client.health_check()

    def send_notification(self, title: str, message: str) -> dict[str, object]:
        result = self.ntfy_client.send(title=title, message=message)
        return {
            "server": result.server,
            "topic": result.topic,
            "status_code": result.status_code,
            "verified": 200 <= result.status_code < 300,
        }


class AndroidLocalSendConnector(BaseConnector):
    connector_id = "android_localsend"
    display_name = "Android LocalSend"
    aliases = ["localsend"]
    category = "android"
    capabilities = ["status", "launch"]
    limitations = ["Direct LocalSend send is not claimed without a verified CLI send path."]

    def __init__(self, client: LocalSendClient) -> None:
        self.client = client

    def health_check(self) -> HealthCheck:
        return self.client.health_check()

    def launch(self) -> dict[str, object]:
        return self.client.launch()


class AndroidSyncthingConnector(BaseConnector):
    connector_id = "android_syncthing"
    display_name = "Android Syncthing"
    aliases = ["syncthing"]
    category = "android"
    capabilities = ["status", "send_text", "send_file"]

    def __init__(self, bridge: SyncthingBridge) -> None:
        self.bridge = bridge

    def health_check(self) -> HealthCheck:
        return self.bridge.health_check()

    def send_text(self, title: str, text: str) -> dict[str, object]:
        return self.bridge.send_text(title=title, text=text)

    def send_file(self, source: Path) -> dict[str, object]:
        return self.bridge.send_file(source=source)


class AndroidKdeConnectConnector(BaseConnector):
    connector_id = "android_kde_connect"
    display_name = "Android KDE Connect"
    aliases = ["kde connect"]
    category = "android"
    capabilities = ["status", "ping", "share"]

    def __init__(self, bridge: KdeConnectBridge) -> None:
        self.bridge = bridge

    def health_check(self) -> HealthCheck:
        return self.bridge.health_check()

    def ping(self) -> dict[str, object]:
        return self.bridge.ping()

    def share(self, path_or_url: str) -> dict[str, object]:
        return self.bridge.share(path_or_url=path_or_url)


class AndroidAdbConnector(BaseConnector):
    connector_id = "android_adb"
    display_name = "Android ADB"
    aliases = ["adb"]
    category = "android"
    capabilities = ["status", "send_file"]

    def __init__(self, bridge: AdbBridge) -> None:
        self.bridge = bridge

    def health_check(self) -> HealthCheck:
        return self.bridge.health_check()

    def list_devices(self) -> list[dict[str, str]]:
        return [device.to_dict() for device in self.bridge.list_devices()]

    def push_file(self, source: Path, remote_path: str | None = None) -> dict[str, object]:
        return self.bridge.push_file(source=source, remote_path=remote_path)


class AndroidScrcpyConnector(BaseConnector):
    connector_id = "android_scrcpy"
    display_name = "Android scrcpy"
    aliases = ["scrcpy", "phone screen"]
    category = "android"
    capabilities = ["status", "launch"]

    def __init__(self, launcher: ScrcpyLauncher) -> None:
        self.launcher = launcher

    def health_check(self) -> HealthCheck:
        return self.launcher.health_check()

    def launch(self) -> dict[str, object]:
        return self.launcher.launch()
