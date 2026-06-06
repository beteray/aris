from __future__ import annotations

from typing import Any

from jarvis.backend.status import FeatureStatus, HealthCheck
from jarvis.smart_home.entity_registry import EntityRegistry, SmartHomeEntity
from jarvis.smart_home.home_assistant_client import HomeAssistantClient
from jarvis.smart_home.private_vault import PrivateVault
from jarvis.smart_home.room_resolver import RoomResolver
from jarvis.smart_home.scene_manager import SceneManager
from jarvis.smart_home.smart_home_config import SmartHomeConfigStore
from jarvis.smart_home.smart_home_memory import SmartHomeMemory
from jarvis.smart_home.smart_home_safety import SmartHomeSafety
from jarvis.smart_home.smart_home_status import SmartHomeStatus, to_feature_status


class SmartHomeConnector:
    SERVICE_MAP = {
        "turn_on_light": ("light", "turn_on", "on"),
        "turn_off_light": ("light", "turn_off", "off"),
        "toggle_light": ("light", "toggle", None),
        "set_brightness": ("light", "turn_on", "on"),
        "set_color": ("light", "turn_on", "on"),
        "set_color_temperature": ("light", "turn_on", "on"),
        "turn_on_switch": ("switch", "turn_on", "on"),
        "turn_off_switch": ("switch", "turn_off", "off"),
        "toggle_switch": ("switch", "toggle", None),
        "set_temperature": ("climate", "set_temperature", None),
        "set_hvac_mode": ("climate", "set_hvac_mode", None),
        "open_cover": ("cover", "open_cover", "open"),
        "close_cover": ("cover", "close_cover", "closed"),
        "stop_cover": ("cover", "stop_cover", None),
        "turn_on_fan": ("fan", "turn_on", "on"),
        "turn_off_fan": ("fan", "turn_off", "off"),
        "toggle_fan": ("fan", "toggle", None),
        "trigger_automation": ("automation", "trigger", None),
        "media_play": ("media_player", "media_play", "playing"),
        "media_pause": ("media_player", "media_pause", "paused"),
        "media_set_volume": ("media_player", "volume_set", None),
        "unlock_lock": ("lock", "unlock", "unlocked"),
        "disarm_alarm": ("alarm_control_panel", "alarm_disarm", "disarmed"),
    }

    def __init__(
        self,
        config_store: SmartHomeConfigStore,
        vault: PrivateVault,
        client: HomeAssistantClient,
        entities: EntityRegistry,
        rooms: RoomResolver,
        scenes: SceneManager,
        safety: SmartHomeSafety,
        memory: SmartHomeMemory,
        trust_rules: Any | None = None,
    ) -> None:
        self.config_store = config_store
        self.vault = vault
        self.client = client
        self.entities = entities
        self.rooms = rooms
        self.scenes = scenes
        self.safety = safety
        self.memory = memory
        self.trust_rules = trust_rules
        self.last_successful_action = ""

    def status(self) -> dict[str, Any]:
        health = self.client.get_health()
        entities = self.entities.list_entities()
        status = str(health.get("status", SmartHomeStatus.ERROR.value))
        if status == SmartHomeStatus.WORKING.value and not entities:
            status = SmartHomeStatus.PARTIAL.value
        return {
            "status": status,
            "config": self.config_store.public_snapshot(),
            "token": self.vault.status(),
            "home_assistant": health,
            "entity_count": len(entities),
            "room_count": len(self.entities.rooms()),
            "scene_count": len(self.scenes.list_scenes()),
            "last_successful_action": self.last_successful_action,
            "last_error": self.client.last_error,
            "safety_mode": "brokered_confirmations",
            "privacy_mode": self._privacy_mode(),
            "recent_actions": self.memory.recent(10),
        }

    def health_check(self) -> HealthCheck:
        data = self.status()
        raw = SmartHomeStatus(str(data["status"]))
        message = {
            SmartHomeStatus.WORKING: "Home Assistant is reachable, authenticated, and entities are registered.",
            SmartHomeStatus.PARTIAL: "Home Assistant is reachable, but no local entity registry entries exist yet.",
            SmartHomeStatus.DISABLED: "Smart Home is optional and currently disabled.",
            SmartHomeStatus.NOT_CONFIGURED: "Smart Home is enabled but Home Assistant URL or secure token is missing.",
            SmartHomeStatus.OFFLINE: "Home Assistant is configured but offline or unreachable.",
            SmartHomeStatus.AUTH_FAILED: "Home Assistant rejected the configured secure token.",
            SmartHomeStatus.ERROR: "Smart Home reported an error.",
        }[raw]
        return HealthCheck(name="smart_home", status=to_feature_status(raw), message=message, details=data)

    def discover_entities(self) -> dict[str, Any]:
        states = self.client.get_states()
        if states.get("status") != SmartHomeStatus.WORKING.value:
            return states
        raw = states.get("data", [])
        discovered = self.entities.discover(raw if isinstance(raw, list) else [])
        return {
            "status": SmartHomeStatus.WORKING.value,
            "message": f"Discovered {len(discovered)} Home Assistant entities.",
            "data": {"entities": [entity.to_dict() for entity in discovered]},
            "verified": True,
        }

    def list_devices(self) -> dict[str, Any]:
        privacy_mode = self._privacy_mode()
        entities = []
        for entity in self.entities.list_entities():
            item = entity.to_dict()
            if privacy_mode:
                item["aliases"] = []
                item["room"] = ""
            entities.append(item)
        return {
            "status": SmartHomeStatus.WORKING.value,
            "message": "Local smart home entity registry loaded.",
            "data": {"entities": entities, "privacy_redacted": privacy_mode},
            "verified": True,
        }

    def list_scenes(self) -> dict[str, Any]:
        return {
            "status": SmartHomeStatus.WORKING.value,
            "message": "Jarvis Smart Scene mappings loaded.",
            "data": {"scenes": self.scenes.list_scenes()},
            "verified": True,
        }

    def scene_plan(self, name: str) -> dict[str, Any]:
        try:
            plan = self.scenes.build_plan(name)
        except ValueError as exc:
            return {"status": SmartHomeStatus.ERROR.value, "message": str(exc), "data": {}, "verified": False}
        return {
            "status": SmartHomeStatus.WORKING.value,
            "message": "Smart Scene plan prepared; no steps were executed.",
            "data": {"plan": plan},
            "verified": True,
        }

    def set_scene_mapping(self, name: str, scene: dict[str, Any]) -> dict[str, Any]:
        try:
            value = self.scenes.set_mapping(name, scene)
        except ValueError as exc:
            return {"status": SmartHomeStatus.ERROR.value, "message": str(exc), "data": {}, "verified": False}
        return {
            "status": SmartHomeStatus.WORKING.value,
            "message": "Jarvis Smart Scene mapping saved locally.",
            "data": {"name": name, "scene": value},
            "verified": True,
        }

    def get_room_status(self, room: str) -> dict[str, Any]:
        entities = self.entities.list_entities(room=room)
        values: list[dict[str, Any]] = []
        skipped: list[str] = []
        for entity in entities:
            if self._privacy_mode() and entity.domain in {"binary_sensor", "lock", "alarm_control_panel", "camera"}:
                skipped.append(entity.entity_id)
                continue
            if entity.domain == "camera" and not bool(self.config_store.snapshot().get("camera_access_enabled")):
                skipped.append(entity.entity_id)
                continue
            result = self.client.get_entity(entity.entity_id)
            if result.get("status") == SmartHomeStatus.WORKING.value:
                values.append(result.get("data", {}))
        if not entities:
            return {"status": SmartHomeStatus.NOT_CONFIGURED.value, "message": f"No entities mapped to room: {room}", "data": {}, "verified": False}
        return {
            "status": SmartHomeStatus.WORKING.value,
            "message": f"Read {len(values)} configured room entities; skipped {len(skipped)} privacy-sensitive entities.",
            "data": {"room": room, "states": values, "configured_count": len(entities), "privacy_skipped": skipped},
            "verified": len(values) + len(skipped) == len(entities),
        }

    def execute(
        self,
        action: str,
        args: dict[str, Any],
        *,
        confirmed: bool = False,
        confirmation_kind: str | None = None,
    ) -> dict[str, Any]:
        autopilot_gate = self._autopilot_gate(action, args)
        if autopilot_gate is not None:
            return autopilot_gate
        if action == "activate_scene":
            return self._activate_scene(args, confirmed=confirmed, confirmation_kind=confirmation_kind)
        if action.startswith(("get_", "read_", "check_")):
            return self._read(action, args, confirmed=confirmed, confirmation_kind=confirmation_kind)
        mapping = self.SERVICE_MAP.get(action)
        if mapping is None:
            return {"status": SmartHomeStatus.ERROR.value, "message": f"Unsupported smart home action: {action}", "data": {}, "verified": False}
        domain, service, expected = mapping
        entity_or_error = self._resolve_entity(args, domain)
        if isinstance(entity_or_error, dict):
            return entity_or_error
        entity = entity_or_error
        decision = self.safety.evaluate(
            action,
            entity,
            self.config_store.snapshot(),
            privacy_mode=self._privacy_mode(),
            confirmed=confirmed,
            confirmation_kind=confirmation_kind,
        )
        if not decision.allowed:
            return {
                "status": "NEEDS_CONFIRMATION" if decision.requires_confirmation else "BLOCKED",
                "message": decision.reason,
                "data": {"safety": decision.to_dict(), "entity_id": entity.entity_id},
                "verified": False,
                "requires_confirmation": decision.requires_confirmation,
                "required_confirmation": decision.required_confirmation,
            }
        payload = {"entity_id": entity.entity_id}
        payload.update(self._service_args(action, args))
        before = self.client.get_entity(entity.entity_id) if expected is None and service == "toggle" else None
        if service == "toggle" and before and before.get("status") == SmartHomeStatus.WORKING.value:
            state = before.get("data", {}).get("state")
            expected = "off" if state == "on" else "on"
        called = self.client.call_service(domain, service, payload)
        if called.get("status") != SmartHomeStatus.WORKING.value:
            return called
        verification = self.client.verify_state(entity.entity_id, expected) if expected else {
            "status": SmartHomeStatus.PARTIAL.value,
            "verified": False,
            "reason": "Action has no stable expected state for REST verification.",
        }
        verified = bool(verification.get("verified"))
        status = SmartHomeStatus.WORKING.value if verified else SmartHomeStatus.PARTIAL.value
        result = {
            "status": status,
            "message": "Smart home action completed and state was verified." if verified else "Home Assistant accepted the action, but the final state was not verified.",
            "data": {"entity": entity.to_dict(), "service": f"{domain}.{service}", "verification": verification},
            "verified": verified,
        }
        self._record(action, entity, result)
        return result

    def _autopilot_gate(self, action: str, args: dict[str, Any]) -> dict[str, Any] | None:
        if not bool(args.get("__autopilot", False)):
            return None
        config = self.config_store.snapshot()
        if not bool(config.get("allow_autopilot_for_low_risk", True)):
            return {
                "status": "BLOCKED",
                "message": "Smart Home Autopilot is disabled by Smart Home configuration.",
                "data": {},
                "verified": False,
            }
        state_changing = not action.startswith(("get_", "read_", "check_", "list_"))
        if self._privacy_mode() and state_changing:
            return {
                "status": "BLOCKED",
                "message": "Privacy Mode blocks proactive Smart Home state changes.",
                "data": {},
                "verified": False,
            }
        if action in {
            "turn_on_switch",
            "turn_off_switch",
            "toggle_switch",
            "set_temperature",
            "set_hvac_mode",
            "open_cover",
            "close_cover",
            "stop_cover",
            "turn_on_fan",
            "turn_off_fan",
            "toggle_fan",
            "trigger_automation",
        }:
            return {
                "status": "NEEDS_CONFIRMATION",
                "message": "Smart Home Autopilot cannot silently run this medium-risk home action.",
                "data": {},
                "verified": False,
                "requires_confirmation": True,
                "required_confirmation": "voice",
            }
        return None

    def _read(self, action: str, args: dict[str, Any], *, confirmed: bool, confirmation_kind: str | None) -> dict[str, Any]:
        domain = {
            "get_temperature": "sensor",
            "read_temperature": "sensor",
            "read_humidity": "sensor",
            "get_sensor_value": "sensor",
            "check_window_open": "binary_sensor",
            "check_door_open": "binary_sensor",
        }.get(action)
        entity_or_error = self._resolve_entity(args, domain)
        if isinstance(entity_or_error, dict):
            return entity_or_error
        entity = entity_or_error
        decision = self.safety.evaluate(
            action,
            entity,
            self.config_store.snapshot(),
            privacy_mode=self._privacy_mode(),
            confirmed=confirmed,
            confirmation_kind=confirmation_kind,
        )
        if not decision.allowed:
            return {
                "status": "NEEDS_CONFIRMATION" if decision.requires_confirmation else "BLOCKED",
                "message": decision.reason,
                "data": {"safety": decision.to_dict()},
                "verified": False,
                "requires_confirmation": decision.requires_confirmation,
                "required_confirmation": decision.required_confirmation,
            }
        result = self.client.get_entity(entity.entity_id)
        self._record(action, entity, result)
        return result

    def _activate_scene(self, args: dict[str, Any], *, confirmed: bool, confirmation_kind: str | None) -> dict[str, Any]:
        scene_name = str(args.get("scene", args.get("target", ""))).strip()
        resolution = self.entities.resolve(scene_name, domain="scene")
        entity = resolution.entity
        if entity is None:
            return {"status": SmartHomeStatus.NOT_CONFIGURED.value, "message": f"Scene entity is not mapped: {scene_name}", "data": {}, "verified": False}
        decision = self.safety.evaluate("activate_scene", entity, self.config_store.snapshot(), privacy_mode=self._privacy_mode(), confirmed=confirmed, confirmation_kind=confirmation_kind)
        if not decision.allowed:
            return {"status": "BLOCKED", "message": decision.reason, "data": {"safety": decision.to_dict()}, "verified": False}
        called = self.client.call_service("scene", "turn_on", {"entity_id": entity.entity_id})
        if called.get("status") != SmartHomeStatus.WORKING.value:
            return called
        result = {
            "status": SmartHomeStatus.PARTIAL.value,
            "message": "Home Assistant accepted scene activation; scenes do not expose a stable final state for REST verification.",
            "data": {"entity": entity.to_dict(), "service": "scene.turn_on"},
            "verified": False,
        }
        self._record("activate_scene", entity, result)
        return result

    def _resolve_entity(self, args: dict[str, Any], domain: str | None) -> SmartHomeEntity | dict[str, Any]:
        entity_id = str(args.get("entity_id", "")).strip()
        if entity_id:
            found = next((entity for entity in self.entities.list_entities() if entity.entity_id == entity_id), None)
            if found:
                return found
            return SmartHomeEntity(entity_id=entity_id, friendly_name=entity_id, domain=entity_id.split(".", 1)[0])
        target = str(args.get("target", "")).strip()
        room_value = str(args.get("room", "")).strip()
        room = self.rooms.resolve(room_value or target, self.entities.rooms()).room
        resolution = self.entities.resolve(target, domain=domain, room=room)
        if resolution.ambiguous:
            return {
                "status": "CLARIFICATION_NEEDED",
                "message": "Smart home target is ambiguous.",
                "data": {"candidates": [entity.to_dict() for entity in resolution.candidates]},
                "verified": False,
            }
        if resolution.entity is None:
            return {
                "status": SmartHomeStatus.NOT_CONFIGURED.value,
                "message": f"No configured smart home entity matches: {target or domain or 'target'}",
                "data": {},
                "verified": False,
            }
        return resolution.entity

    def _service_args(self, action: str, args: dict[str, Any]) -> dict[str, Any]:
        if action == "set_brightness":
            pct = max(0, min(100, int(args.get("brightness_pct", 50))))
            return {"brightness_pct": pct}
        if action == "set_color":
            return {"color_name": str(args.get("color", ""))}
        if action == "set_color_temperature":
            return {"color_temp_kelvin": int(args.get("kelvin", 3000))}
        if action == "set_temperature":
            return {"temperature": float(args.get("temperature"))}
        if action == "set_hvac_mode":
            return {"hvac_mode": str(args.get("hvac_mode", ""))}
        if action == "media_set_volume":
            return {"volume_level": max(0.0, min(1.0, float(args.get("volume_level", 0.5))))}
        return {}

    def _privacy_mode(self) -> bool:
        if self.trust_rules is None:
            return True
        return bool(self.trust_rules.snapshot().get("privacy_mode", True))

    def _record(self, action: str, entity: SmartHomeEntity, result: dict[str, Any]) -> None:
        if result.get("status") == SmartHomeStatus.WORKING.value and result.get("verified"):
            self.last_successful_action = action
        self.memory.record(
            {
                "action": action,
                "entity_id": entity.entity_id,
                "room": entity.room,
                "status": result.get("status"),
                "verified": result.get("verified", False),
            },
            privacy_mode=self._privacy_mode(),
        )
