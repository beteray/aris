from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from jarvis.ai.ollama_client import OllamaClient, OLLAMA_OFFLINE_MESSAGE
from jarvis.backend.config import JarvisConfig
from jarvis.backend.status import FeatureStatus, HealthCheck


RECOMMENDED_MODELS = [
    "llama3.1:8b",
    "qwen2.5-coder:7b",
    "mistral:7b",
    "qwen3-vl:8b-instruct",
    "gemma3:4b",
    "qwen3-embedding:0.6b",
    "qwen3:8b",
    "qwen2.5:7b",
]


@dataclass(frozen=True)
class ModelRoleStatus:
    role: str
    configured_model: str
    status: FeatureStatus
    installed: bool
    fallback_model: str | None = None
    fallback_installed: bool = False
    selected_model: str | None = None
    message: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "role": self.role,
            "configured_model": self.configured_model,
            "status": self.status.value,
            "installed": self.installed,
            "fallback_model": self.fallback_model,
            "fallback_installed": self.fallback_installed,
            "selected_model": self.selected_model,
            "message": self.message,
        }


@dataclass
class ModelRegistry:
    config: JarvisConfig
    ollama: OllamaClient
    last_test_result: dict[str, Any] = field(default_factory=lambda: {"status": "NOT_RUN"})

    def installed_models(self) -> list[str]:
        return self.ollama.get_available_model_names()

    def role_statuses(self) -> list[ModelRoleStatus]:
        installed = set(self.installed_models())
        running = bool(installed) or self.ollama.is_running()
        statuses: list[ModelRoleStatus] = []
        for role, configured_model in sorted(self.config.ai_model_roles.items()):
            fallback = self.config.ai_model_fallbacks.get(role)
            installed_configured = configured_model in installed
            installed_fallback = bool(fallback and fallback in installed)
            if not running:
                status = FeatureStatus.NOT_CONFIGURED
                selected = None
                message = OLLAMA_OFFLINE_MESSAGE
            elif installed_configured:
                status = FeatureStatus.WORKING
                selected = configured_model
                message = "Configured model is installed."
            elif installed_fallback:
                status = FeatureStatus.WORKING
                selected = fallback
                message = "Configured model is missing; using installed fallback."
            else:
                status = FeatureStatus.NOT_CONFIGURED
                selected = None
                message = f"MISSING_MODEL: {configured_model}; no installed fallback is available."
            statuses.append(
                ModelRoleStatus(
                    role=role,
                    configured_model=configured_model,
                    status=status,
                    installed=installed_configured,
                    fallback_model=fallback,
                    fallback_installed=installed_fallback,
                    selected_model=selected,
                    message=message,
                )
            )
        return statuses

    def get_status(self) -> dict[str, Any]:
        installed = self.installed_models()
        installed_set = set(installed)
        role_statuses = self.role_statuses()
        return {
            "provider": self.config.ai_provider,
            "ollama_base_url": self.config.ollama_base_url,
            "ollama_running": bool(installed) or self.ollama.is_running(),
            "installed_model_count": len(installed),
            "installed_models": installed,
            "configured_main_model": self.config.ollama_model,
            "configured_chat_model": self.config.ai_model_roles.get("MAIN_CHAT", ""),
            "configured_coding_model": self.config.ai_model_roles.get("CODING", ""),
            "configured_fallback_model": self.config.ai_model_fallbacks.get("MAIN_CHAT", ""),
            "main_model_installed": self.config.ollama_model in installed_set,
            "main_model_test_status": self.last_test_result,
            "configured_roles": dict(sorted(self.config.ai_model_roles.items())),
            "fallbacks": dict(sorted(self.config.ai_model_fallbacks.items())),
            "missing_recommended_models": [model for model in RECOMMENDED_MODELS if model not in installed_set],
            "role_statuses": [status.to_dict() for status in role_statuses],
            "show_model_thinking": self.config.show_model_thinking,
        }

    def test_role(self, role: str = "MAIN_CHAT") -> dict[str, Any]:
        role_key = role.upper()
        selected = None
        for status in self.role_statuses():
            if status.role == role_key:
                selected = status.selected_model
                break
        if not selected:
            self.last_test_result = {"status": FeatureStatus.NOT_CONFIGURED.value, "role": role_key}
            return self.last_test_result
        result = self.ollama.generate("Respond with one short word: OK", model=selected)
        self.last_test_result = {
            "status": result.status.value,
            "role": role_key,
            "model": selected,
            "message": result.message,
        }
        return self.last_test_result

    def health_check(self) -> HealthCheck:
        status = self.get_status()
        if not status["ollama_running"]:
            health_status = FeatureStatus.NOT_CONFIGURED
            message = OLLAMA_OFFLINE_MESSAGE
        elif any(item["status"] == FeatureStatus.WORKING.value for item in status["role_statuses"]):
            health_status = FeatureStatus.WORKING
            message = "Ollama model registry has at least one usable configured role."
        else:
            health_status = FeatureStatus.NOT_CONFIGURED
            message = "Ollama is reachable, but no configured model roles are usable."
        return HealthCheck(name="ollama_models", status=health_status, message=message, details=status)
