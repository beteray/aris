from __future__ import annotations

from typing import Any

from jarvis.ai.command_classifier import CommandClassifier
from jarvis.ai.embedding_client import EmbeddingClient
from jarvis.ai.model_registry import ModelRegistry
from jarvis.ai.model_router import ModelRouter
from jarvis.ai.vision_smoke import VisionSmokeClient
from jarvis.backend.status import FeatureStatus, HealthCheck


class AIWorkflowStatus:
    def __init__(
        self,
        registry: ModelRegistry,
        router: ModelRouter,
        command_classifier: CommandClassifier,
        embedding_client: EmbeddingClient,
        vision_smoke: VisionSmokeClient,
    ) -> None:
        self.registry = registry
        self.router = router
        self.command_classifier = command_classifier
        self.embedding_client = embedding_client
        self.vision_smoke = vision_smoke

    def to_dict(self) -> dict[str, Any]:
        workflows = {
            "MAIN_CHAT": self._main_chat_status(),
            "FAST_COMMAND": self.command_classifier.health_status(),
            "MEMORY_EMBEDDING": self.embedding_client.health_status(),
            "VISION_SCREEN": self.vision_smoke.health_status(),
        }
        return {
            "workflows": workflows,
            "workflow_statuses": [
                {"role": role, **payload}
                for role, payload in workflows.items()
            ],
        }

    def health_check(self) -> HealthCheck:
        details = self.to_dict()
        statuses = [
            str(item.get("status", FeatureStatus.NOT_CONFIGURED.value))
            for item in details["workflows"].values()
        ]
        if FeatureStatus.ERROR.value in statuses:
            status = FeatureStatus.ERROR
        elif all(item == FeatureStatus.WORKING.value for item in statuses):
            status = FeatureStatus.WORKING
        elif any(item in {FeatureStatus.WORKING.value, FeatureStatus.PARTIAL.value} for item in statuses):
            status = FeatureStatus.PARTIAL
        else:
            status = FeatureStatus.NOT_CONFIGURED
        return HealthCheck(
            name="ai_model_workflows",
            status=status,
            message="Phase 1.9 AI model workflow statuses are available.",
            details=details,
        )

    def _main_chat_status(self) -> dict[str, Any]:
        route = self.router.route("chat")
        test_result = self.registry.last_test_result
        return {
            "status": route.status.value,
            "role": route.role,
            "configured_model": route.configured_model,
            "selected_model": route.selected_model,
            "fallback_model": route.fallback_model,
            "used_fallback": route.used_fallback,
            "test_result": test_result,
            "message": (
                "MAIN_CHAT route is available; use /ai/chat or Test MAIN_CHAT for a real generation test."
                if route.selected_model
                else route.message
            ),
        }
