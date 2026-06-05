from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

from jarvis.ai.model_registry import ModelRegistry
from jarvis.backend.status import FeatureStatus


class ModelTask(str, Enum):
    CHAT = "chat"
    NATURAL_COMMAND = "natural_command"
    SIMPLE_COMMAND = "simple_command"
    MEMORY_EMBEDDING = "memory_embedding"
    SCREEN_ANALYSIS = "screen_analysis"
    CODING = "coding"
    FALLBACK = "fallback"


TASK_ROLES: dict[ModelTask, str] = {
    ModelTask.CHAT: "MAIN_CHAT",
    ModelTask.NATURAL_COMMAND: "MAIN_CHAT",
    ModelTask.SIMPLE_COMMAND: "FAST_COMMAND",
    ModelTask.MEMORY_EMBEDDING: "MEMORY_EMBEDDING",
    ModelTask.SCREEN_ANALYSIS: "VISION_SCREEN",
    ModelTask.CODING: "CODING",
    ModelTask.FALLBACK: "MAIN_CHAT",
}


@dataclass(frozen=True)
class ModelRoute:
    task: str
    role: str
    selected_model: str | None
    status: FeatureStatus
    configured_model: str | None
    fallback_model: str | None = None
    used_fallback: bool = False
    message: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "task": self.task,
            "role": self.role,
            "selected_model": self.selected_model,
            "status": self.status.value,
            "configured_model": self.configured_model,
            "fallback_model": self.fallback_model,
            "used_fallback": self.used_fallback,
            "message": self.message,
        }


class ModelRouter:
    def __init__(self, registry: ModelRegistry) -> None:
        self.registry = registry

    def route(self, task: str | ModelTask) -> ModelRoute:
        model_task = task if isinstance(task, ModelTask) else self._task_from_value(task)
        role = TASK_ROLES.get(model_task, "MAIN_CHAT")
        for status in self.registry.role_statuses():
            if status.role != role:
                continue
            used_fallback = bool(status.selected_model and status.selected_model != status.configured_model)
            return ModelRoute(
                task=model_task.value,
                role=role,
                selected_model=status.selected_model,
                status=status.status,
                configured_model=status.configured_model,
                fallback_model=status.fallback_model,
                used_fallback=used_fallback,
                message=status.message,
            )
        return ModelRoute(
            task=model_task.value,
            role=role,
            selected_model=None,
            status=FeatureStatus.NOT_CONFIGURED,
            configured_model=None,
            message=f"No model role configured for {role}.",
        )

    def _task_from_value(self, value: str) -> ModelTask:
        normalized = value.strip().lower()
        for task in ModelTask:
            if task.value == normalized:
                return task
        return ModelTask.FALLBACK
