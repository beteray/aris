from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path
from typing import Any

from jarvis.backend.config import JarvisConfig
from jarvis.backend.connector_registry import ConnectorRegistry
from jarvis.backend.status import FeatureStatus, HealthCheck
from jarvis.backend.process_utils import run_process
from jarvis.ai.ollama_client import OllamaClient


RECOMMENDED_RUNTIME_MODELS = {
    "default_chat_model": "llama3.1:8b",
    "coding_model": "qwen2.5-coder:7b",
    "fallback_model": "mistral:7b",
}


class SetupAssistant:
    CLI_COMPONENTS = {
        "git": ["git"],
        "ollama": ["ollama"],
        "faster_whisper_cli": ["faster-whisper", "whisper-ctranslate2"],
        "piper_tts": ["piper"],
        "localsend": ["localsend"],
        "syncthing": ["syncthing"],
        "kde_connect": ["kdeconnect-cli"],
        "adb": ["adb"],
        "scrcpy": ["scrcpy"],
    }

    def __init__(self, config: JarvisConfig, connectors: ConnectorRegistry, app_discovery: Any | None = None) -> None:
        self.config = config
        self.connectors = connectors
        self.app_discovery = app_discovery

    def status(self) -> dict[str, Any]:
        components: dict[str, Any] = {}
        components["python"] = {
            "status": FeatureStatus.WORKING.value,
            "path": sys.executable,
            "version": sys.version.split()[0],
        }
        components["venv"] = {
            "status": FeatureStatus.WORKING.value if sys.prefix != sys.base_prefix else FeatureStatus.NOT_CONFIGURED.value,
            "path": sys.prefix,
        }
        for name, commands in self.CLI_COMPONENTS.items():
            found = next((shutil.which(command) for command in commands if shutil.which(command)), None)
            components[name] = {
                "status": FeatureStatus.WORKING.value if found else FeatureStatus.NOT_CONFIGURED.value,
                "path": found,
            }
        if importlib.util.find_spec("faster_whisper"):
            components["faster_whisper_cli"] = {
                "status": FeatureStatus.PARTIAL.value,
                "path": components["faster_whisper_cli"].get("path"),
                "message": "faster-whisper Python package is installed; live microphone transcription is not verified.",
            }
        components["playwright"] = {
            "status": FeatureStatus.WORKING.value if importlib.util.find_spec("playwright") else FeatureStatus.NOT_CONFIGURED.value,
        }
        components["searxng"] = {
            "status": FeatureStatus.PARTIAL.value if self.config.search_provider == "searxng" and self.config.searxng_url else FeatureStatus.NOT_CONFIGURED.value,
            "url": self.config.searxng_url,
            "config_source": self.config.searxng_config_source,
            "reachable": None,
            "provider": "searxng" if self.config.search_provider == "searxng" and self.config.searxng_url else "browser_fallback",
            "browser_fallback_available": True,
            "test_command": f'"{sys.executable}" tools/check_live_web_research.py',
            "setup_check_command": f'"{sys.executable}" tools/check_searxng_setup.py',
            "session_helper": r"call scripts\setup_searxng_env.cmd --apply-session",
            "example_config": {"web_search": {"provider": "searxng", "searxng_url": "http://127.0.0.1:8080"}},
            "preferred_environment_variable": "ARIS_SEARXNG_URL",
            "message": "Configured but not live-tested." if self.config.searxng_url else "SearXNG is not configured.",
        }
        components["ntfy"] = {
            "status": FeatureStatus.PARTIAL.value if self.config.ntfy_topic else FeatureStatus.NOT_CONFIGURED.value,
            "server": self.config.ntfy_server,
            "topic_configured": bool(self.config.ntfy_topic),
        }
        audio = self._audio_endpoints()
        components["microphone"] = audio["microphone"]
        components["output_audio"] = audio["output_audio"]
        ollama = OllamaClient(self.config)
        server_running = ollama.is_running()
        installed_models = ollama.get_available_model_names() if server_running else []
        components["ollama_server"] = {
            "status": FeatureStatus.WORKING.value if server_running else FeatureStatus.NOT_CONFIGURED.value,
            "url": self.config.ollama_base_url,
            "reachable": server_running,
        }
        components["ollama_models"] = {
            "status": FeatureStatus.WORKING.value if installed_models else FeatureStatus.NOT_CONFIGURED.value,
            "models": installed_models,
            "count": len(installed_models),
        }
        components.update(self._model_roles(installed_models))
        connector_checks = [connector.health_check().to_dict() for connector in self.connectors.list_connectors()]
        components["smart_home"] = self._connector_component("home_assistant")
        components["android_bridge"] = self._android_component(connector_checks)
        components["app_connectors"] = self._app_connectors_component(connector_checks)
        components["app_discovery"] = self._app_discovery_component()
        missing = sorted(name for name, item in components.items() if item.get("status") == FeatureStatus.NOT_CONFIGURED.value)
        recommendations = self._recommendations(components)
        return {
            "components": components,
            "connectors": connector_checks,
            "missing": missing,
            "recommendations": recommendations,
            "next_step": recommendations[0]["message"] if recommendations else "Podstawowe komponenty runtime są skonfigurowane.",
            "installs_silently": False,
            "stores_secrets": False,
        }

    def plan(self, category: str = "all") -> dict[str, Any]:
        status = self.status()
        clean = category.strip().lower() or "all"
        commands: list[dict[str, Any]] = []
        mapping = {
            "git": "winget install --id Git.Git",
            "ollama": "winget install --id Ollama.Ollama",
            "piper_tts": "Configure a trusted local Piper installation manually.",
            "faster_whisper_cli": f'"{sys.executable}" -m pip install faster-whisper',
            "playwright": f'"{sys.executable}" -m pip install playwright',
            "adb": "Install Android platform-tools from the official Android developer site.",
            "scrcpy": "winget install --id Genymobile.scrcpy",
            "syncthing": "winget install --id Syncthing.Syncthing",
            "kde_connect": "winget install --id KDE.KDEConnect",
            "localsend": "winget install --id LocalSend.LocalSend",
            "searxng": "Set ARIS_SEARXNG_URL or web_search.searxng_url in data/config.json, then run tools/check_live_web_research.py.",
            "ntfy": "Set android.ntfy.topic in data/config.json or JARVIS_NTFY_TOPIC.",
            "default_chat_model": "ollama pull llama3.1:8b",
            "coding_model": "ollama pull qwen2.5-coder:7b",
            "fallback_model": "ollama pull mistral:7b",
            "smart_home": "Run tools/setup_smart_home.py and configure Home Assistant securely.",
        }
        category_members = {
            "voice": {"faster_whisper_cli", "piper_tts", "microphone", "output_audio"},
            "models": {"ollama", "ollama_server", "ollama_models", "default_chat_model", "coding_model", "fallback_model"},
            "android": {"adb", "scrcpy", "syncthing", "kde_connect", "localsend", "ntfy"},
            "search": {"searxng"},
            "smart_home": {"smart_home"},
        }
        selected = category_members.get(clean, set(status["missing"]))
        for name in status["missing"]:
            if clean != "all" and name not in selected:
                continue
            commands.append(
                {
                    "component": name,
                    "command_or_instruction": mapping.get(name, "Manual setup required."),
                    "requires_confirmation": True,
                    "will_execute": False,
                }
            )
        return {
            "category": clean,
            "missing": [item["component"] for item in commands],
            "steps": commands,
            "will_execute": False,
            "message": "Setup plan only. No winget/pip/model download command was executed.",
        }

    def self_repair_plan(self) -> dict[str, Any]:
        status = self.status()
        return {
            "status": FeatureStatus.PARTIAL.value if status["missing"] else FeatureStatus.WORKING.value,
            "diagnosis": status,
            "plan": self.plan("all"),
            "will_execute": False,
            "message": "Self-Repair diagnoses and plans only; it does not install or modify the system silently.",
        }

    def health_check(self) -> HealthCheck:
        status = self.status()
        health = FeatureStatus.PARTIAL if status["missing"] else FeatureStatus.WORKING
        return HealthCheck(
            name="setup_assistant",
            status=health,
            message=f"Setup Assistant detected {len(status['missing'])} missing/unconfigured component(s).",
            details={"missing": status["missing"], "installs_silently": False},
        )

    def _model_roles(self, installed_models: list[str]) -> dict[str, Any]:
        installed = set(installed_models)
        configured = {
            "default_chat_model": self.config.ai_model_roles.get("MAIN_CHAT", ""),
            "coding_model": self.config.ai_model_roles.get("CODING", ""),
            "fallback_model": self.config.ai_model_fallbacks.get("MAIN_CHAT", ""),
        }
        return {
            name: {
                "status": FeatureStatus.WORKING.value if model and model in installed else FeatureStatus.NOT_CONFIGURED.value,
                "model": model,
                "installed": bool(model and model in installed),
                "recommended": RECOMMENDED_RUNTIME_MODELS[name],
                "message": "Configured model is installed." if model and model in installed else f"MISSING_MODEL: {model or RECOMMENDED_RUNTIME_MODELS[name]}",
            }
            for name, model in configured.items()
        }

    def _audio_endpoints(self) -> dict[str, dict[str, Any]]:
        if not sys.platform.startswith("win"):
            unavailable = {"status": FeatureStatus.NOT_CONFIGURED.value, "message": "Windows audio endpoint detection is unavailable."}
            return {"microphone": unavailable, "output_audio": unavailable}
        try:
            completed = run_process(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    "Get-PnpDevice -Class AudioEndpoint -Status OK | Select-Object FriendlyName | ConvertTo-Json -Compress",
                ],
                timeout=8,
            )
            if completed.returncode != 0:
                failure = {
                    "status": FeatureStatus.ERROR.value,
                    "devices": [],
                    "message": "Windows audio endpoint detection command failed.",
                    "returncode": completed.returncode,
                    "stderr": completed.stderr.strip(),
                }
                return {"microphone": dict(failure), "output_audio": dict(failure)}
            raw = json.loads(completed.stdout or "[]")
            rows = raw if isinstance(raw, list) else [raw] if isinstance(raw, dict) else []
            names = [str(item.get("FriendlyName", "")).strip() for item in rows if item.get("FriendlyName")]
        except Exception as exc:
            failure = {
                "status": FeatureStatus.ERROR.value,
                "devices": [],
                "message": f"Windows audio endpoint detection failed: {exc}",
            }
            return {"microphone": dict(failure), "output_audio": dict(failure)}
        microphone = [name for name in names if any(marker in name.casefold() for marker in ["microphone", "mikrofon", "input"])]
        output = [name for name in names if name not in microphone]
        return {
            "microphone": self._detected_audio_component(microphone, "microphone"),
            "output_audio": self._detected_audio_component(output, "audio output"),
        }

    def _detected_audio_component(self, devices: list[str], label: str) -> dict[str, Any]:
        if not devices:
            return {"status": FeatureStatus.NOT_CONFIGURED.value, "devices": [], "message": f"No active {label} endpoint detected."}
        return {
            "status": FeatureStatus.PARTIAL.value,
            "devices": devices,
            "message": f"{len(devices)} active {label} endpoint(s) detected; live audio flow is not verified.",
        }

    def _connector_component(self, connector_id: str) -> dict[str, Any]:
        connector = self.connectors.get(connector_id)
        if connector is None:
            return {"status": FeatureStatus.NOT_CONFIGURED.value, "message": f"Connector not registered: {connector_id}"}
        return connector.health_check().to_dict()

    def _android_component(self, checks: list[dict[str, Any]]) -> dict[str, Any]:
        android = [item for item in checks if str(item.get("name", "")).startswith("android_")]
        working = [item for item in android if item.get("status") == FeatureStatus.WORKING.value]
        return {
            "status": FeatureStatus.WORKING.value if working else FeatureStatus.NOT_CONFIGURED.value,
            "working_providers": [item["name"] for item in working],
            "providers": android,
            "message": f"{len(working)} Android provider(s) verified." if working else "No Android bridge provider is configured and verified.",
        }

    def _app_connectors_component(self, checks: list[dict[str, Any]]) -> dict[str, Any]:
        app_ids = {"spotify", "discord", "obs", "vscode", "game_launcher"}
        apps = [item for item in checks if item.get("name") in app_ids]
        usable = [item for item in apps if item.get("status") in {FeatureStatus.WORKING.value, FeatureStatus.PARTIAL.value}]
        return {
            "status": FeatureStatus.PARTIAL.value if usable else FeatureStatus.NOT_CONFIGURED.value,
            "usable": [item["name"] for item in usable],
            "connectors": apps,
            "message": f"{len(usable)} app connector(s) detected as launchable/running." if usable else "No optional app connector is currently usable.",
        }

    def _app_discovery_component(self) -> dict[str, Any]:
        if self.app_discovery is None:
            return {"status": FeatureStatus.NOT_CONFIGURED.value, "message": "Universal app discovery is unavailable."}
        apps = self.app_discovery.list_apps()
        return {
            "status": FeatureStatus.WORKING.value,
            "discovered_count": len(apps),
            "learned_count": sum(1 for app in apps if app.source == "taught"),
            "broken_count": sum(1 for app in apps if app.status == "BROKEN"),
            "needs_verification_count": sum(1 for app in apps if app.status in {"UNKNOWN", "PARTIAL"}),
            "gui_status": FeatureStatus.PARTIAL.value,
            "management_cli": "tools/manage_apps.py",
            "message": f"{len(apps)} apps indexed; {sum(1 for app in apps if app.source == 'taught')} learned.",
        }

    def _recommendations(self, components: dict[str, Any]) -> list[dict[str, Any]]:
        groups = [
            (1, "Ollama/models", ["ollama_server", "default_chat_model", "coding_model", "fallback_model"]),
            (2, "STT/TTS voice", ["faster_whisper_cli", "piper_tts", "microphone", "output_audio"]),
            (3, "web/search provider", ["searxng"]),
            (4, "Android bridge", ["android_bridge", "ntfy", "localsend", "syncthing", "kde_connect", "adb", "scrcpy"]),
            (5, "app connectors", ["app_connectors"]),
            (6, "Smart Home", ["smart_home"]),
        ]
        recommendations: list[dict[str, Any]] = []
        for priority, label, names in groups:
            for name in names:
                item = components.get(name, {})
                if item.get("status") not in {FeatureStatus.NOT_CONFIGURED.value, FeatureStatus.ERROR.value}:
                    continue
                model = item.get("model")
                if model:
                    message = f"Najbliższy krok: brakuje modelu {model}. Pobierz go komendą: ollama pull {model}"
                else:
                    message = f"Najbliższy krok ({label}): skonfiguruj {name}."
                recommendations.append({"priority": priority, "category": label, "component": name, "message": message})
        return recommendations
