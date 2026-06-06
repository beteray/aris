from __future__ import annotations

import argparse
import json
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from jarvis.backend.action_types import ActionStatus
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.status import FeatureStatus
from jarvis.smart_home.entity_registry import SmartHomeEntity
from jarvis.smart_home.home_assistant_client import HomeAssistantResponse


SMART_HOME_TOOLS = {
    "smart_home.status",
    "smart_home.discover",
    "smart_home.list_devices",
    "smart_home.list_scenes",
    "smart_home.get_device_status",
    "smart_home.get_room_status",
    "smart_home.get_temperature",
    "smart_home.get_sensor_value",
    "smart_home.check_window_open",
    "smart_home.check_door_open",
    "smart_home.turn_on_light",
    "smart_home.turn_off_light",
    "smart_home.toggle_light",
    "smart_home.set_brightness",
    "smart_home.set_color",
    "smart_home.set_color_temperature",
    "smart_home.activate_scene",
    "smart_home.turn_on_switch",
    "smart_home.turn_off_switch",
    "smart_home.toggle_switch",
    "smart_home.set_temperature",
    "smart_home.set_hvac_mode",
    "smart_home.open_cover",
    "smart_home.close_cover",
    "smart_home.stop_cover",
    "smart_home.unlock_lock",
    "smart_home.disarm_alarm",
    "smart_home.scene_plan",
    "smart_home.set_scene_mapping",
    "smart_home.media_play",
    "smart_home.media_pause",
    "smart_home.media_set_volume",
    "smart_home.turn_on_fan",
    "smart_home.turn_off_fan",
    "smart_home.toggle_fan",
    "smart_home.trigger_automation",
    "smart_home.disable",
}


class FakeHomeAssistant:
    def __init__(self) -> None:
        self.states: dict[str, dict[str, Any]] = {
            "light.bedroom": {
                "entity_id": "light.bedroom",
                "state": "on",
                "attributes": {"friendly_name": "Bedroom Light"},
            },
            "sensor.room_temperature": {
                "entity_id": "sensor.room_temperature",
                "state": "21.5",
                "attributes": {"friendly_name": "Room Temperature"},
            },
            "binary_sensor.window": {
                "entity_id": "binary_sensor.window",
                "state": "off",
                "attributes": {"friendly_name": "Window"},
            },
            "lock.front_door": {
                "entity_id": "lock.front_door",
                "state": "locked",
                "attributes": {"friendly_name": "Front Door"},
            },
            "alarm_control_panel.home": {
                "entity_id": "alarm_control_panel.home",
                "state": "armed_home",
                "attributes": {"friendly_name": "Home Alarm"},
            },
            "scene.gaming": {
                "entity_id": "scene.gaming",
                "state": "scening",
                "attributes": {"friendly_name": "Gaming"},
            },
        }
        self.calls: list[dict[str, Any]] = []

    def transport(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        data: dict[str, Any] | None,
        timeout: float,
    ) -> HomeAssistantResponse:
        path = urlsplit(url).path
        assert headers.get("Authorization") == "Bearer fake-secure-token"
        if path == "/api/":
            return HomeAssistantResponse(200, {"message": "API running."})
        if path == "/api/states":
            return HomeAssistantResponse(200, list(self.states.values()))
        if path.startswith("/api/states/"):
            entity_id = path.removeprefix("/api/states/")
            state = self.states.get(entity_id)
            return HomeAssistantResponse(200 if state else 404, state)
        if path == "/api/services":
            return HomeAssistantResponse(200, [])
        if path.startswith("/api/services/") and method == "POST":
            _, _, _, domain, service = path.split("/", 4)
            payload = data or {}
            entity_id = str(payload.get("entity_id", ""))
            self.calls.append({"domain": domain, "service": service, "data": payload})
            if entity_id in self.states:
                if service in {"turn_on", "unlock"}:
                    self.states[entity_id]["state"] = "on" if domain != "lock" else "unlocked"
                elif service in {"turn_off"}:
                    self.states[entity_id]["state"] = "off"
                elif service == "toggle":
                    self.states[entity_id]["state"] = "off" if self.states[entity_id]["state"] == "on" else "on"
                elif service == "alarm_disarm":
                    self.states[entity_id]["state"] = "disarmed"
            return HomeAssistantResponse(200, [])
        return HomeAssistantResponse(404, None)


@dataclass
class SmartHomeCheck:
    name: str
    passed: bool
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": "PASS" if self.passed else "FAIL", "message": self.message, "details": self.details}


def _record(results: list[SmartHomeCheck], name: str, passed: bool, message: str, **details: Any) -> None:
    results.append(SmartHomeCheck(name, passed, message, details))


def _configured_runtime(root: Path) -> tuple[Any, FakeHomeAssistant]:
    runtime = create_runtime(root)
    runtime.smart_home.config_store.update(enabled=True, home_assistant_url="http://fake-home-assistant:8123")
    fake = FakeHomeAssistant()
    runtime.smart_home.client.token_provider = lambda: "fake-secure-token"
    runtime.smart_home.client.transport = fake.transport
    runtime.smart_home.entities.upsert(
        SmartHomeEntity(
            entity_id="light.bedroom",
            friendly_name="Bedroom Light",
            aliases=["swiatlo", "swiatlo w pokoju", "lampka"],
            room="pokoj",
            domain="light",
        )
    )
    runtime.smart_home.entities.upsert(
        SmartHomeEntity(
            entity_id="sensor.room_temperature",
            friendly_name="Room Temperature",
            aliases=["temperatura w pokoju"],
            room="pokoj",
            domain="sensor",
            risk_level="READ_ONLY",
        )
    )
    runtime.smart_home.entities.upsert(
        SmartHomeEntity(
            entity_id="binary_sensor.window",
            friendly_name="Window",
            aliases=["okno"],
            room="pokoj",
            domain="binary_sensor",
            risk_level="READ_ONLY",
        )
    )
    runtime.smart_home.entities.upsert(
        SmartHomeEntity(entity_id="lock.front_door", friendly_name="Front Door", aliases=["drzwi"], domain="lock", risk_level="HIGH_RISK")
    )
    runtime.smart_home.entities.upsert(
        SmartHomeEntity(entity_id="alarm_control_panel.home", friendly_name="Home Alarm", aliases=["alarm"], domain="alarm_control_panel", risk_level="HIGH_RISK")
    )
    runtime.smart_home.entities.upsert(
        SmartHomeEntity(entity_id="scene.gaming", friendly_name="Gaming", aliases=["gaming"], domain="scene")
    )
    return runtime, fake


def run_smart_home_checks(root: Path, live_smart_home: bool = False) -> list[SmartHomeCheck]:
    results: list[SmartHomeCheck] = []
    with tempfile.TemporaryDirectory(prefix="jarvis_smart_home_") as tmp:
        temp_root = Path(tmp)
        runtime = create_runtime(temp_root)
        config_text = (temp_root / "data" / "smart_home_config.json").read_text(encoding="utf-8")
        missing = sorted(SMART_HOME_TOOLS - runtime.tools.names())
        health = runtime.smart_home.health_check()
        _record(
            results,
            "registry_config_and_honest_default",
            not missing
            and '"token"' not in config_text
            and '"access_token"' not in config_text
            and health.status == FeatureStatus.DISABLED,
            "Smart Home tools exist, config has no plaintext token, and the default status is honestly DISABLED.",
            missing=missing,
            health=health.to_dict(),
        )

        runtime.smart_home.config_store.update(enabled=True)
        not_configured = runtime.smart_home.client.check_connection()
        _record(
            results,
            "client_not_configured",
            not_configured.get("status") == "NOT_CONFIGURED",
            "Home Assistant client does not fake a connection without URL and secure token.",
            result=not_configured,
        )

        runtime, fake = _configured_runtime(temp_root)
        alias = runtime.smart_home.entities.resolve("zgas swiatlo w pokoju", domain="light", room="pokoj")
        room = runtime.smart_home.rooms.resolve("moj pokoj", runtime.smart_home.entities.rooms())
        _record(
            results,
            "entity_and_room_resolution",
            alias.entity is not None and alias.entity.entity_id == "light.bedroom" and room.room == "pokoj",
            "Entity aliases and natural room aliases resolve to configured local records.",
            alias=alias.entity.to_dict() if alias.entity else None,
            room=room.__dict__,
        )

        commands = {
            "light": runtime.ncu.parse("Jarvis, zgas swiatlo w pokoju"),
            "temperature": runtime.ncu.parse("Jaka jest temperatura w pokoju?"),
            "window": runtime.ncu.parse("Czy okno jest otwarte?"),
            "lock": runtime.ncu.parse("Odblokuj drzwi"),
            "scene": runtime.ncu.parse("Tryb noc"),
        }
        _record(
            results,
            "ncu_routing",
            commands["light"].actions[0].tool_name == "smart_home.turn_off_light"
            and commands["temperature"].actions[0].tool_name == "smart_home.get_temperature"
            and commands["window"].actions[0].tool_name == "smart_home.check_window_open"
            and commands["lock"].actions[0].tool_name == "smart_home.unlock_lock"
            and commands["lock"].actions[0].requires_confirmation
            and commands["scene"].actions[0].tool_name == "smart_home.scene_plan",
            "Natural light, scene, sensor, and high-risk commands route to brokered Smart Home tools.",
            commands={key: value.to_dict() for key, value in commands.items()},
        )

        runtime.set_mode("ASSIST")
        light = runtime.broker.execute("smart_home.turn_off_light", args={"target": "swiatlo w pokoju"})
        _record(
            results,
            "verified_low_risk_light",
            light.status == ActionStatus.SUCCESS
            and light.verification.get("verified") is True
            and fake.states["light.bedroom"]["state"] == "off",
            "A low-risk light action calls the fake Home Assistant service and verifies the resulting state.",
            result=light.to_dict(),
            calls=fake.calls,
        )

        runtime.set_mode("CONTROL")
        lock = runtime.broker.execute("smart_home.unlock_lock", args={"target": "drzwi"}, confirmed=True, confirmation_kind="popup")
        alarm = runtime.broker.execute("smart_home.disarm_alarm", args={"target": "alarm"}, confirmed=True, confirmation_kind="popup")
        _record(
            results,
            "high_risk_blocked_by_default",
            lock.status == ActionStatus.BLOCKED
            and alarm.status == ActionStatus.BLOCKED
            and fake.states["lock.front_door"]["state"] == "locked"
            and fake.states["alarm_control_panel.home"]["state"] == "armed_home",
            "Locks and alarms remain blocked even after broker confirmation until explicitly enabled.",
            lock=lock.to_dict(),
            alarm=alarm.to_dict(),
        )

        runtime.set_mode("SAFE")
        private_sensor = runtime.broker.execute("smart_home.check_window_open", args={"target": "okno"})
        runtime.set_mode("CONTROL")
        confirmed_sensor = runtime.broker.execute(
            "smart_home.check_window_open",
            args={"target": "okno"},
            confirmed=True,
            confirmation_kind="voice",
        )
        _record(
            results,
            "privacy_mode",
            private_sensor.status == ActionStatus.NEEDS_CONFIRMATION
            and confirmed_sensor.status == ActionStatus.SUCCESS,
            "Privacy Mode requires confirmation before reading a presence-sensitive binary sensor.",
            unconfirmed=private_sensor.to_dict(),
            confirmed=confirmed_sensor.to_dict(),
        )

        runtime.set_mode("ASSIST")
        runtime.trust_rules.set_autopilot_enabled(True)
        private_auto = runtime.broker.execute(
            "autopilot.execute",
            args={"tool_name": "smart_home.turn_on_light", "args": {"target": "swiatlo w pokoju"}},
        )
        runtime.trust_rules.set_privacy_mode(False)
        allowed_auto = runtime.broker.execute(
            "autopilot.execute",
            args={"tool_name": "smart_home.turn_on_light", "args": {"target": "swiatlo w pokoju"}},
        )
        blocked_lock_auto = runtime.broker.execute(
            "autopilot.execute",
            args={"tool_name": "smart_home.unlock_lock", "args": {"target": "drzwi"}},
        )
        _record(
            results,
            "autopilot_safety",
            private_auto.status == ActionStatus.BLOCKED
            and allowed_auto.status == ActionStatus.SUCCESS
            and allowed_auto.verification.get("used_action_broker") is True
            and blocked_lock_auto.status == ActionStatus.BLOCKED,
            "Smart Home Autopilot uses the broker, respects Privacy Mode, allows verified low-risk control, and blocks locks.",
            privacy_block=private_auto.to_dict(),
            allowed=allowed_auto.to_dict(),
            lock=blocked_lock_auto.to_dict(),
        )

        plan = runtime.broker.execute("smart_home.scene_plan", args={"scene": "night"})
        health = runtime.smart_home.health_check()
        _record(
            results,
            "scene_plan_and_health",
            plan.status == ActionStatus.SUCCESS
            and plan.data["plan"]["executes_now"] is False
            and plan.data["plan"]["uses_action_broker"] is True
            and health.status == FeatureStatus.WORKING,
            "Smart Scenes produce visible broker plans and configured fake Home Assistant health is WORKING.",
            plan=plan.to_dict(),
            health=health.to_dict(),
        )

    if live_smart_home:
        runtime = create_runtime(root)
        health = runtime.smart_home.health_check()
        _record(
            results,
            "live_smart_home",
            health.status == FeatureStatus.WORKING,
            "Explicit live Home Assistant health check completed.",
            health=health.to_dict(),
        )
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Run safe offline Jarvis Smart Home acceptance checks.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--live-smart-home", action="store_true")
    args = parser.parse_args()
    results = run_smart_home_checks(Path(args.root).resolve(), live_smart_home=args.live_smart_home)
    failed = [item for item in results if not item.passed]
    payload = {
        "overall_status": "PASS" if not failed else "FAIL",
        "passed": len(results) - len(failed),
        "total": len(results),
        "checks": [item.to_dict() for item in results],
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"Jarvis Smart Home acceptance: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for item in results:
            print(f"[{'PASS' if item.passed else 'FAIL'}] {item.name}: {item.message}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
