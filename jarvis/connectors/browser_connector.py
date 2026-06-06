from __future__ import annotations

import webbrowser
from urllib.parse import urlparse

from jarvis.backend.status import FeatureStatus, HealthCheck
from jarvis.connectors.base_connector import BaseConnector


class BrowserConnector(BaseConnector):
    connector_id = "browser"
    display_name = "Browser Basic"
    aliases = ["browser", "web", "przegladarka"]
    category = "browser"
    capabilities = ["status", "open_url"]
    risk_levels = {"status": "READ_ONLY", "open_url": "LOW_RISK"}
    verification = {"status": "local_runtime", "open_url": "default_browser_accepts_request"}
    fallbacks = ["system default browser"]
    limitations = ["Browser automation and page reading are not implemented in this connector."]

    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name=self.connector_id,
            status=FeatureStatus.WORKING,
            message="Browser connector can request URL opens through the system default browser.",
            details={"metadata": self.metadata()},
        )

    def open_url(self, url: str) -> dict[str, object]:
        parsed = urlparse(url.strip())
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("Only full http/https URLs are allowed in Phase 1.")
        opened = webbrowser.open(url, new=2)
        if not opened:
            raise RuntimeError("The default browser rejected the open request.")
        return {
            "url": url,
            "verified": True,
            "verification_note": "The system default browser accepted the URL open request.",
        }
