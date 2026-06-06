from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any


def _normalize(value: str) -> str:
    text = unicodedata.normalize("NFKD", value.casefold())
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(text.replace("ł", "l").split())


@dataclass(frozen=True)
class SmartHomeIntent:
    tool_name: str
    args: dict[str, Any] = field(default_factory=dict)


class SmartHomeIntentResolver:
    def parse(self, text: str) -> SmartHomeIntent | None:
        normalized = _normalize(text).strip(" .,!?:;")

        scene = re.match(r"^(?:tryb|scene|scena)\s+(?P<scene>noc|night|film|movie|stream|streaming)$", normalized)
        if scene:
            return SmartHomeIntent("smart_home.scene_plan", {"scene": scene.group("scene")})
        scene = re.match(r"^(?:uruchom|aktywuj|activate)\s+(?:scene|scena)\s+(?P<scene>.+)$", normalized)
        if scene:
            return SmartHomeIntent("smart_home.activate_scene", {"scene": scene.group("scene")})

        if normalized in {"lista urzadzen smart home", "pokaz urzadzenia smart home", "list smart home devices"}:
            return SmartHomeIntent("smart_home.list_devices")
        if normalized in {"lista scen", "pokaz sceny", "list scenes"}:
            return SmartHomeIntent("smart_home.list_scenes")
        if normalized in {"status smart home", "sprawdz smart home", "home assistant status"}:
            return SmartHomeIntent("smart_home.status")
        if normalized in {"co jest w pokoju", "sprawdz pokoj", "room status"}:
            return SmartHomeIntent("smart_home.get_room_status", {"room": "pokoj"})

        percent = re.search(r"(?P<value>\d{1,3})\s*%", normalized)
        if any(word in normalized for word in {"przyciemnij", "jasnosc", "brightness"}):
            target = self._target_after(normalized, ["przyciemnij", "ustaw jasnosc", "brightness"])
            return SmartHomeIntent(
                "smart_home.set_brightness",
                {"target": target or "swiatlo", "brightness_pct": int(percent.group("value")) if percent else 50},
            )

        if any(word in normalized for word in {"temperatura", "temperature"}):
            if any(word in normalized for word in {"ustaw", "set"}):
                number = re.search(r"(?P<value>-?\d{1,2}(?:[.,]\d)?)", normalized)
                return SmartHomeIntent(
                    "smart_home.set_temperature",
                    {"target": normalized, "temperature": float(number.group("value").replace(",", ".")) if number else None},
                )
            return SmartHomeIntent("smart_home.get_temperature", {"target": normalized})

        if "okno" in normalized or "window" in normalized:
            return SmartHomeIntent("smart_home.check_window_open", {"target": normalized})
        if "drzwi" in normalized or "door" in normalized:
            if any(word in normalized for word in {"odblokuj", "unlock"}):
                return SmartHomeIntent("smart_home.unlock_lock", {"target": normalized})
            return SmartHomeIntent("smart_home.check_door_open", {"target": normalized})
        if "alarm" in normalized and any(word in normalized for word in {"wylacz", "disable", "disarm"}):
            return SmartHomeIntent("smart_home.disarm_alarm", {"target": normalized})

        light_word = any(word in normalized for word in {"swiatlo", "lamp", "lampka", "ledy", "light"})
        if light_word:
            color_match = re.search(r"(?:na|color|kolor)\s+(?P<color>niebiesk\w*|czerwon\w*|zielon\w*|bial\w*|blue|red|green|white)$", normalized)
            if color_match:
                colors = {
                    "niebieski": "blue",
                    "niebiesko": "blue",
                    "czerwony": "red",
                    "czerwono": "red",
                    "zielony": "green",
                    "zielono": "green",
                    "bialy": "white",
                    "bialo": "white",
                }
                raw = color_match.group("color")
                return SmartHomeIntent("smart_home.set_color", {"target": normalized, "color": colors.get(raw, raw)})
            if any(word in normalized for word in {"zgas", "wylacz", "turn off"}):
                return SmartHomeIntent("smart_home.turn_off_light", {"target": normalized})
            if any(word in normalized for word in {"wlacz", "turn on"}):
                return SmartHomeIntent("smart_home.turn_on_light", {"target": normalized})
            if any(word in normalized for word in {"przelacz", "toggle"}):
                return SmartHomeIntent("smart_home.toggle_light", {"target": normalized})
        return None

    def _target_after(self, value: str, prefixes: list[str]) -> str:
        result = value
        for prefix in prefixes:
            result = result.replace(prefix, "", 1)
        return result.strip()
