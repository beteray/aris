from __future__ import annotations

import json
from pathlib import Path
from typing import Any


DEFAULT_SMART_HOME_CONFIG: dict[str, Any] = {
    "enabled": False,
    "provider": "home_assistant",
    "home_assistant_url": "",
    "token_storage": "vault",
    "default_room": "",
    "allow_autopilot_for_low_risk": True,
    "require_confirmation_for_medium_risk": True,
    "require_confirmation_for_high_risk": True,
    "camera_access_enabled": False,
    "lock_control_enabled": False,
    "alarm_control_enabled": False,
    "high_power_plug_control_enabled": False,
}


class SmartHomeConfigStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._write(DEFAULT_SMART_HOME_CONFIG)

    def snapshot(self) -> dict[str, Any]:
        try:
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            loaded = {}
        if not isinstance(loaded, dict):
            loaded = {}
        loaded.pop("token", None)
        loaded.pop("access_token", None)
        return {**DEFAULT_SMART_HOME_CONFIG, **loaded}

    def update(self, **values: Any) -> dict[str, Any]:
        forbidden = {"token", "access_token", "long_lived_token"}
        if forbidden.intersection(values):
            raise ValueError("Tokens must not be stored in smart_home_config.json.")
        data = self.snapshot()
        data.update(values)
        self._write(data)
        return data

    def public_snapshot(self) -> dict[str, Any]:
        data = self.snapshot()
        data["home_assistant_url_configured"] = bool(str(data.get("home_assistant_url", "")).strip())
        data["home_assistant_url"] = self._redact_url(str(data.get("home_assistant_url", "")))
        return data

    def _write(self, data: dict[str, Any]) -> None:
        self.path.write_text(json.dumps(data, indent=2, ensure_ascii=True), encoding="utf-8")

    def _redact_url(self, value: str) -> str:
        if not value:
            return ""
        if "://" not in value:
            return "configured"
        scheme, remainder = value.split("://", 1)
        host = remainder.split("/", 1)[0]
        return f"{scheme}://{host}"
