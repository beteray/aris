from __future__ import annotations

import base64
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jarvis.ai.model_router import ModelRouter
from jarvis.ai.ollama_client import OllamaClient
from jarvis.backend.status import FeatureStatus


@dataclass(frozen=True)
class VisionSmokeResult:
    status: FeatureStatus
    message: str
    data: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"status": self.status.value, "message": self.message, "data": self.data}


class VisionSmokeClient:
    def __init__(self, router: ModelRouter, ollama: OllamaClient) -> None:
        self.router = router
        self.ollama = ollama
        self.last_test_result: dict[str, Any] = {"status": "NOT_RUN"}

    def describe_image(self, image_path: str | Path, prompt: str | None = None) -> VisionSmokeResult:
        route = self.router.route("screen_analysis")
        if route.selected_model is None:
            result = VisionSmokeResult(
                status=route.status,
                message=route.message,
                data={"route": route.to_dict()},
            )
            self.last_test_result = result.to_dict()
            return result

        path = Path(image_path).expanduser()
        if not path.exists() or not path.is_file():
            result = VisionSmokeResult(
                status=FeatureStatus.ERROR,
                message=f"Image path does not exist: {path}",
                data={"model": route.selected_model, "image_path": str(path)},
            )
            self.last_test_result = result.to_dict()
            return result

        try:
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        except OSError as exc:
            result = VisionSmokeResult(
                status=FeatureStatus.ERROR,
                message=f"Could not read image path: {exc}",
                data={"model": route.selected_model, "image_path": str(path)},
            )
            self.last_test_result = result.to_dict()
            return result

        response = self.ollama.generate_with_images(
            (prompt or "Describe this image in one short sentence.").strip(),
            [encoded],
            model=route.selected_model,
        )
        result = VisionSmokeResult(
            status=response.status,
            message=response.message,
            data={
                "model": response.data.get("model", route.selected_model),
                "image_path": str(path),
                "route": route.to_dict(),
            },
        )
        self.last_test_result = result.to_dict()
        return result

    def health_status(self) -> dict[str, Any]:
        route = self.router.route("screen_analysis")
        if route.selected_model is None:
            return {
                "status": route.status.value,
                "role": route.role,
                "configured_model": route.configured_model,
                "selected_model": route.selected_model,
                "fallback_model": route.fallback_model,
                "last_test_result": self.last_test_result,
                "message": route.message,
            }
        last_status = str(self.last_test_result.get("status", "NOT_RUN"))
        if last_status == FeatureStatus.WORKING.value:
            status = FeatureStatus.WORKING
        elif last_status == FeatureStatus.NOT_CONFIGURED.value:
            status = FeatureStatus.NOT_CONFIGURED
        else:
            status = FeatureStatus.PARTIAL
        return {
            "status": status.value,
            "role": route.role,
            "configured_model": route.configured_model,
            "selected_model": route.selected_model,
            "fallback_model": route.fallback_model,
            "last_test_result": self.last_test_result,
            "message": (
                "VISION_SCREEN smoke path passed a real image test."
                if status == FeatureStatus.WORKING
                else (
                    "Vision model is installed, but the live vision API smoke is not configured or failed."
                    if status == FeatureStatus.NOT_CONFIGURED
                    else "Vision model is installed; debug/smoke image workflow exists, but full screen reader is not implemented."
                )
            ),
        }
