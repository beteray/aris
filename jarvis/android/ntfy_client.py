from __future__ import annotations

import urllib.error
import urllib.request
from dataclasses import dataclass

from jarvis.backend.config import JarvisConfig
from jarvis.backend.status import FeatureStatus, HealthCheck


@dataclass(frozen=True)
class NtfySendResult:
    server: str
    topic: str
    status_code: int


class NtfyClient:
    def __init__(self, config: JarvisConfig) -> None:
        self.config = config

    @property
    def configured(self) -> bool:
        return bool(self.config.ntfy_server and self.config.ntfy_topic)

    def health_check(self) -> HealthCheck:
        if not self.config.ntfy_topic:
            return HealthCheck(
                name="android_ntfy",
                status=FeatureStatus.NOT_CONFIGURED,
                message="ntfy topic is not configured.",
                details={"server": self.config.ntfy_server},
            )
        return HealthCheck(
            name="android_ntfy",
            status=FeatureStatus.PARTIAL,
            message="ntfy topic is configured; send test required to verify delivery.",
            details={"server": self.config.ntfy_server, "topic_set": True},
        )

    def send(self, title: str, message: str) -> NtfySendResult:
        if not self.config.ntfy_topic:
            raise RuntimeError("ntfy topic is not configured.")
        if not message.strip():
            raise ValueError("Notification message cannot be empty.")

        url = f"{self.config.ntfy_server}/{self.config.ntfy_topic}"
        request = urllib.request.Request(
            url,
            data=message.encode("utf-8"),
            method="POST",
            headers={"Title": title.strip() or "Jarvis"},
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return NtfySendResult(
                    server=self.config.ntfy_server,
                    topic=self.config.ntfy_topic,
                    status_code=int(response.status),
                )
        except urllib.error.URLError as exc:
            raise RuntimeError(f"ntfy send failed: {exc}") from exc
