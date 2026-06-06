from __future__ import annotations

import json
import socket
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable

from jarvis.smart_home.smart_home_config import SmartHomeConfigStore
from jarvis.smart_home.smart_home_status import SmartHomeStatus


@dataclass(frozen=True)
class HomeAssistantResponse:
    status_code: int
    data: Any


Transport = Callable[[str, str, dict[str, str], dict[str, Any] | None, float], HomeAssistantResponse]


class HomeAssistantClient:
    def __init__(
        self,
        config_store: SmartHomeConfigStore,
        token_provider: Callable[[], str | None],
        *,
        timeout_seconds: float = 4.0,
        transport: Transport | None = None,
    ) -> None:
        self.config_store = config_store
        self.token_provider = token_provider
        self.timeout_seconds = timeout_seconds
        self.transport = transport or self._urllib_transport
        self.last_error = ""

    def check_connection(self) -> dict[str, Any]:
        readiness = self._readiness()
        if readiness is not None:
            return readiness
        response = self._request("GET", "/api/")
        if response["status"] == SmartHomeStatus.WORKING.value:
            return {
                "status": SmartHomeStatus.WORKING.value,
                "message": "Home Assistant API is reachable and authenticated.",
                "verified": True,
            }
        return response

    def get_states(self) -> dict[str, Any]:
        return self._request("GET", "/api/states")

    def get_entity(self, entity_id: str) -> dict[str, Any]:
        if not entity_id.strip():
            return self._error(SmartHomeStatus.ERROR, "Entity id cannot be empty.")
        return self._request("GET", f"/api/states/{entity_id.strip()}")

    def call_service(self, domain: str, service: str, data: dict[str, Any]) -> dict[str, Any]:
        if not domain.strip() or not service.strip():
            return self._error(SmartHomeStatus.ERROR, "Domain and service are required.")
        return self._request("POST", f"/api/services/{domain.strip()}/{service.strip()}", data)

    def get_services(self) -> dict[str, Any]:
        return self._request("GET", "/api/services")

    def verify_state(self, entity_id: str, expected_state: str) -> dict[str, Any]:
        result = self.get_entity(entity_id)
        actual = result.get("data", {}).get("state") if isinstance(result.get("data"), dict) else None
        verified = result.get("status") == SmartHomeStatus.WORKING.value and actual == expected_state
        return {
            "status": SmartHomeStatus.WORKING.value if verified else SmartHomeStatus.ERROR.value,
            "verified": verified,
            "entity_id": entity_id,
            "expected_state": expected_state,
            "actual_state": actual,
        }

    def get_areas_or_rooms_if_available(self) -> dict[str, Any]:
        return {
            "status": SmartHomeStatus.PARTIAL.value,
            "message": "Area discovery requires a Home Assistant websocket/config API and is not claimed by the REST client.",
            "data": [],
        }

    def get_devices_if_available(self) -> dict[str, Any]:
        states = self.get_states()
        if states.get("status") != SmartHomeStatus.WORKING.value:
            return states
        return {
            "status": SmartHomeStatus.PARTIAL.value,
            "message": "REST states are available; full device-registry discovery is not exposed by this client.",
            "data": states.get("data", []),
        }

    def get_entities_by_domain(self, domain: str) -> dict[str, Any]:
        states = self.get_states()
        if states.get("status") != SmartHomeStatus.WORKING.value:
            return states
        prefix = f"{domain.strip()}."
        entities = [
            state for state in states.get("data", [])
            if isinstance(state, dict) and str(state.get("entity_id", "")).startswith(prefix)
        ]
        return {
            "status": SmartHomeStatus.WORKING.value,
            "message": f"Found {len(entities)} {domain} entities.",
            "data": entities,
        }

    def get_health(self) -> dict[str, Any]:
        connection = self.check_connection()
        states: dict[str, Any] | None = None
        if connection.get("status") == SmartHomeStatus.WORKING.value:
            states = self.get_states()
        status = connection.get("status", SmartHomeStatus.ERROR.value)
        if states is not None and states.get("status") != SmartHomeStatus.WORKING.value:
            status = states.get("status", SmartHomeStatus.ERROR.value)
        return {
            "status": status,
            "connection": connection,
            "states": states,
            "last_error": self.last_error,
        }

    def _readiness(self) -> dict[str, Any] | None:
        config = self.config_store.snapshot()
        if not bool(config.get("enabled")):
            return self._error(SmartHomeStatus.DISABLED, "Smart Home is disabled.")
        if not str(config.get("home_assistant_url", "")).strip():
            return self._error(SmartHomeStatus.NOT_CONFIGURED, "Home Assistant URL is not configured.")
        if not self.token_provider():
            return self._error(SmartHomeStatus.NOT_CONFIGURED, "Home Assistant token is not available securely.")
        return None

    def _request(self, method: str, path: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
        readiness = self._readiness()
        if readiness is not None:
            return readiness
        config = self.config_store.snapshot()
        url = str(config["home_assistant_url"]).rstrip("/") + path
        token = self.token_provider() or ""
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        try:
            response = self.transport(method, url, headers, data, self.timeout_seconds)
        except urllib.error.HTTPError as exc:
            if exc.code in {401, 403}:
                return self._error(SmartHomeStatus.AUTH_FAILED, "Home Assistant authentication failed.")
            if exc.code == 404:
                return self._error(SmartHomeStatus.ERROR, "Home Assistant entity or API endpoint was not found.")
            return self._error(SmartHomeStatus.ERROR, f"Home Assistant returned HTTP {exc.code}.")
        except (TimeoutError, socket.timeout, urllib.error.URLError, OSError) as exc:
            return self._error(SmartHomeStatus.OFFLINE, f"Home Assistant is offline or unreachable: {exc}")
        except Exception as exc:
            return self._error(SmartHomeStatus.ERROR, f"Home Assistant request failed: {exc}")
        if response.status_code in {401, 403}:
            return self._error(SmartHomeStatus.AUTH_FAILED, "Home Assistant authentication failed.")
        if response.status_code == 404:
            return self._error(SmartHomeStatus.ERROR, "Home Assistant entity or API endpoint was not found.")
        if not 200 <= response.status_code < 300:
            return self._error(SmartHomeStatus.ERROR, f"Home Assistant returned HTTP {response.status_code}.")
        self.last_error = ""
        return {
            "status": SmartHomeStatus.WORKING.value,
            "message": "Home Assistant request completed.",
            "data": response.data,
            "status_code": response.status_code,
            "verified": True,
        }

    def _error(self, status: SmartHomeStatus, message: str) -> dict[str, Any]:
        if status in {SmartHomeStatus.ERROR, SmartHomeStatus.OFFLINE, SmartHomeStatus.AUTH_FAILED}:
            self.last_error = message
        return {"status": status.value, "message": message, "data": None, "verified": False}

    def _urllib_transport(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        data: dict[str, Any] | None,
        timeout: float,
    ) -> HomeAssistantResponse:
        payload = json.dumps(data).encode("utf-8") if data is not None else None
        request = urllib.request.Request(url, data=payload, headers=headers, method=method)
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
            parsed = json.loads(body) if body else None
            return HomeAssistantResponse(status_code=int(response.status), data=parsed)
