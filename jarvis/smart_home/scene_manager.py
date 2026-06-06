from __future__ import annotations

import json
from pathlib import Path
from typing import Any


DEFAULT_SCENES: dict[str, dict[str, Any]] = {
    "gaming": {
        "aliases": ["gaming", "tryb gaming", "tryb grania"],
        "steps": [
            {"tool_name": "smart_home.activate_scene", "args": {"scene": "gaming"}, "optional": True},
            {"tool_name": "app_connector.launch", "args": {"connector_id": "discord"}, "optional": True},
            {"tool_name": "app_connector.launch", "args": {"connector_id": "spotify"}, "optional": True},
            {"tool_name": "system.status", "args": {}, "optional": False},
        ],
    },
    "focus": {
        "aliases": ["focus", "tryb focus", "tryb skupienia"],
        "steps": [
            {"tool_name": "smart_home.activate_scene", "args": {"scene": "focus"}, "optional": True},
            {"tool_name": "today.next_step", "args": {}, "optional": False},
        ],
    },
    "night": {
        "aliases": ["night", "noc", "tryb noc"],
        "steps": [
            {"tool_name": "smart_home.activate_scene", "args": {"scene": "night"}, "optional": True},
            {"tool_name": "today.snapshot", "args": {}, "optional": False},
        ],
    },
    "streaming": {
        "aliases": ["streaming", "stream", "tryb stream"],
        "steps": [
            {"tool_name": "smart_home.activate_scene", "args": {"scene": "streaming"}, "optional": True},
            {"tool_name": "mode.streaming.plan", "args": {}, "optional": False},
        ],
    },
    "movie": {
        "aliases": ["movie", "film", "tryb film"],
        "steps": [
            {"tool_name": "smart_home.activate_scene", "args": {"scene": "movie"}, "optional": True},
            {"tool_name": "app_connector.launch", "args": {"connector_id": "media"}, "optional": True},
        ],
    },
}


class SceneManager:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._write(DEFAULT_SCENES)

    def list_scenes(self) -> dict[str, dict[str, Any]]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return dict(DEFAULT_SCENES)
        return data if isinstance(data, dict) else dict(DEFAULT_SCENES)

    def set_mapping(self, name: str, scene: dict[str, Any]) -> dict[str, Any]:
        clean_name = name.strip().casefold()
        if not clean_name:
            raise ValueError("Scene name cannot be empty.")
        data = self.list_scenes()
        data[clean_name] = scene
        self._write(data)
        return data[clean_name]

    def resolve(self, value: str) -> str | None:
        normalized = " ".join(value.casefold().split())
        for name, scene in self.list_scenes().items():
            aliases = [name, *scene.get("aliases", [])]
            if normalized in {" ".join(str(alias).casefold().split()) for alias in aliases}:
                return name
        return None

    def build_plan(self, name: str) -> dict[str, Any]:
        resolved = self.resolve(name) or name.strip().casefold()
        scene = self.list_scenes().get(resolved)
        if scene is None:
            raise ValueError(f"Unknown Jarvis Smart Scene: {name}")
        return {
            "scene": resolved,
            "steps": scene.get("steps", []),
            "executes_now": False,
            "uses_action_broker": True,
            "risk_note": "Every step must be executed separately through the Action Broker.",
        }

    def _write(self, data: dict[str, Any]) -> None:
        self.path.write_text(json.dumps(data, indent=2, ensure_ascii=True), encoding="utf-8")
