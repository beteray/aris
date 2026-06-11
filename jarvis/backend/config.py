from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any


DEFAULT_CONFIG: dict[str, Any] = {
    "default_mode": "SAFE",
    "ai": {
        "provider": "ollama",
        "ollama_base_url": "http://127.0.0.1:11434",
        "timeout_seconds": 30,
        "roles": {
            "MAIN_CHAT": "qwen3:8b",
            "FAST_COMMAND": "gemma3:4b",
            "MEMORY_EMBEDDING": "qwen3-embedding:0.6b",
            "VISION_SCREEN": "qwen3-vl:8b-instruct",
            "CODING": "qwen3:8b",
        },
        "fallbacks": {
            "MAIN_CHAT": "qwen2.5:7b",
            "FAST_COMMAND": "qwen3:8b",
            "CODING": "qwen2.5:7b",
        },
        "show_model_thinking": False,
    },
    "ollama": {
        "base_url": "http://127.0.0.1:11434",
        "model": "qwen3:8b",
        "timeout_seconds": 30,
    },
    "android": {
        "ntfy": {
            "server": "https://ntfy.sh",
            "topic": "",
        },
        "localsend": {
            "app_path": "",
            "cli_path": "",
        },
        "syncthing": {
            "shared_folder": "",
        },
        "kde_connect": {
            "cli_path": "",
            "device_id": "",
        },
        "adb": {
            "adb_path": "",
            "device_id": "",
        },
        "scrcpy": {
            "scrcpy_path": "",
        }
    },
    "web_search": {
        "provider": "searxng",
        "searxng_url": "",
        "timeout_seconds": 15,
        "max_results": 5,
        "language": "pl",
        "region": "PL",
        "browser_fallback_url": "https://www.google.com/search?q={query}",
    },
    "apps": {
        "aliases": {
            "notepad": "notepad.exe",
            "calculator": "calc.exe",
            "paint": "mspaint.exe",
        }
    },
    "application_connectors": {
        "spotify": {
            "executable": "",
            "process_names": ["Spotify.exe"],
            "fallback_commands": ["spotify"],
        },
        "discord": {
            "executable": "",
            "process_names": ["Discord.exe"],
            "fallback_commands": ["discord"],
        },
        "obs": {
            "executable": "",
            "process_names": ["obs64.exe", "obs32.exe"],
            "fallback_commands": ["obs64", "obs"],
        },
        "vscode": {
            "executable": "",
            "process_names": ["Code.exe"],
            "fallback_commands": ["code"],
        },
        "game_launcher": {
            "executable": "",
            "process_names": [],
            "fallback_commands": [],
        },
    },
    "allowed_folders": [
        "%USERPROFILE%\\Desktop",
        "%USERPROFILE%\\Downloads",
        "%USERPROFILE%\\Documents",
    ],
}


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _deep_merge(default: dict[str, Any], loaded: dict[str, Any]) -> dict[str, Any]:
    merged: dict[str, Any] = dict(default)
    for key, value in loaded.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Config file must contain a JSON object: {path}")
    return data


@dataclass(frozen=True)
class JarvisConfig:
    root_dir: Path
    raw: dict[str, Any]

    @property
    def data_dir(self) -> Path:
        return self.root_dir / "data"

    @property
    def logs_dir(self) -> Path:
        return self.root_dir / "logs"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "jarvis.db"

    @property
    def default_mode(self) -> str:
        return str(self.raw.get("default_mode", "SAFE"))

    @property
    def ollama_base_url(self) -> str:
        return os.environ.get(
            "JARVIS_OLLAMA_BASE_URL",
            str(
                self.raw.get("ai", {}).get(
                    "ollama_base_url",
                    self.raw.get("ollama", {}).get("base_url", ""),
                )
            ),
        ).rstrip("/")

    @property
    def ollama_model(self) -> str:
        return os.environ.get(
            "JARVIS_OLLAMA_MODEL",
            self.ai_model_roles.get("MAIN_CHAT", str(self.raw.get("ollama", {}).get("model", ""))),
        ).strip()

    @property
    def ollama_timeout_seconds(self) -> int:
        return int(
            self.raw.get("ai", {}).get(
                "timeout_seconds",
                self.raw.get("ollama", {}).get("timeout_seconds", 30),
            )
        )

    @property
    def ai_provider(self) -> str:
        return str(self.raw.get("ai", {}).get("provider", "ollama")).strip() or "ollama"

    @property
    def ai_model_roles(self) -> dict[str, str]:
        roles = self.raw.get("ai", {}).get("roles", {})
        if not isinstance(roles, dict):
            return {}
        return {str(key).upper(): str(value).strip() for key, value in roles.items() if str(value).strip()}

    @property
    def ai_model_fallbacks(self) -> dict[str, str]:
        fallbacks = self.raw.get("ai", {}).get("fallbacks", {})
        if not isinstance(fallbacks, dict):
            return {}
        return {str(key).upper(): str(value).strip() for key, value in fallbacks.items() if str(value).strip()}

    @property
    def show_model_thinking(self) -> bool:
        return bool(self.raw.get("ai", {}).get("show_model_thinking", False))

    @property
    def ntfy_server(self) -> str:
        return str(self.raw.get("android", {}).get("ntfy", {}).get("server", "")).rstrip("/")

    @property
    def ntfy_topic(self) -> str:
        return os.environ.get(
            "JARVIS_NTFY_TOPIC",
            str(self.raw.get("android", {}).get("ntfy", {}).get("topic", "")),
        ).strip()

    @property
    def localsend_app_path(self) -> str:
        return str(self.raw.get("android", {}).get("localsend", {}).get("app_path", "")).strip()

    @property
    def localsend_cli_path(self) -> str:
        return str(self.raw.get("android", {}).get("localsend", {}).get("cli_path", "")).strip()

    @property
    def syncthing_shared_folder(self) -> Path | None:
        value = str(self.raw.get("android", {}).get("syncthing", {}).get("shared_folder", "")).strip()
        if not value:
            return None
        return Path(os.path.expandvars(value)).expanduser()

    @property
    def kde_connect_cli_path(self) -> str:
        return str(self.raw.get("android", {}).get("kde_connect", {}).get("cli_path", "")).strip()

    @property
    def kde_connect_device_id(self) -> str:
        return str(self.raw.get("android", {}).get("kde_connect", {}).get("device_id", "")).strip()

    @property
    def adb_path(self) -> str:
        return str(self.raw.get("android", {}).get("adb", {}).get("adb_path", "")).strip()

    @property
    def adb_device_id(self) -> str:
        return str(self.raw.get("android", {}).get("adb", {}).get("device_id", "")).strip()

    @property
    def scrcpy_path(self) -> str:
        return str(self.raw.get("android", {}).get("scrcpy", {}).get("scrcpy_path", "")).strip()

    @property
    def searxng_url(self) -> str:
        return os.environ.get(
            "ARIS_SEARXNG_URL",
            os.environ.get(
                "SEARXNG_URL",
                str(self.raw.get("web_search", {}).get("searxng_url", "")),
            ),
        ).rstrip("/")

    @property
    def searxng_config_source(self) -> str:
        if os.environ.get("ARIS_SEARXNG_URL"):
            return "ARIS_SEARXNG_URL"
        if os.environ.get("SEARXNG_URL"):
            return "SEARXNG_URL"
        if str(self.raw.get("web_search", {}).get("searxng_url", "")).strip():
            return "data/config.json"
        return "none"

    @property
    def search_provider(self) -> str:
        return os.environ.get("SEARCH_PROVIDER", str(self.raw.get("web_search", {}).get("provider", "searxng"))).strip()

    @property
    def search_timeout_seconds(self) -> int:
        return max(1, min(int(self.raw.get("web_search", {}).get("timeout_seconds", 15)), 60))

    @property
    def search_max_results(self) -> int:
        return max(1, min(int(self.raw.get("web_search", {}).get("max_results", 5)), 20))

    @property
    def search_language(self) -> str:
        return str(self.raw.get("web_search", {}).get("language", "pl")).strip()

    @property
    def search_browser_fallback_url(self) -> str:
        return str(
            self.raw.get("web_search", {}).get("browser_fallback_url", "https://www.google.com/search?q={query}")
        ).strip()

    @property
    def app_aliases(self) -> dict[str, str]:
        aliases = self.raw.get("apps", {}).get("aliases", {})
        if not isinstance(aliases, dict):
            return {}
        return {str(key).lower(): str(value) for key, value in aliases.items()}

    @property
    def allowed_folders(self) -> list[Path]:
        folders = self.raw.get("allowed_folders", [])
        result: list[Path] = []
        if isinstance(folders, list):
            for folder in folders:
                expanded = os.path.expandvars(str(folder))
                result.append(Path(expanded).expanduser())
        return result

    def get_app_target(self, name: str) -> str:
        normalized = name.strip().lower()
        return self.app_aliases.get(normalized, name.strip())

    def app_connector_config(self, connector_id: str) -> dict[str, Any]:
        connectors = self.raw.get("application_connectors", {})
        if not isinstance(connectors, dict):
            return {}
        data = connectors.get(connector_id, {})
        return data if isinstance(data, dict) else {}


def load_config(root_dir: Path | None = None) -> JarvisConfig:
    root = Path(root_dir) if root_dir is not None else project_root()
    data_dir = root / "data"
    logs_dir = root / "logs"
    data_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    config_path = data_dir / "config.json"
    if not config_path.exists():
        config_path.write_text(json.dumps(DEFAULT_CONFIG, indent=2), encoding="utf-8")

    loaded = _read_json(config_path)
    merged = _deep_merge(DEFAULT_CONFIG, loaded)
    return JarvisConfig(root_dir=root, raw=merged)
