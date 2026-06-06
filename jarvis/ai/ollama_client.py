from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from jarvis.ai.llm_client import ChatResponse
from jarvis.backend.config import JarvisConfig
from jarvis.backend.status import FeatureStatus, HealthCheck


OLLAMA_OFFLINE_MESSAGE = "Ollama is not running. Start Ollama or run: ollama serve."


class OllamaClient:
    def __init__(self, config: JarvisConfig, logger: Any | None = None) -> None:
        self.config = config
        self.logger = logger
        self._last_error: str | None = None

    def is_running(self) -> bool:
        try:
            self._request_json("GET", "/api/tags")
            self._last_error = None
            return True
        except RuntimeError as exc:
            self._last_error = str(exc)
            self._log_error("ollama_unreachable", str(exc))
            return False

    def list_models(self) -> list[dict[str, Any]]:
        try:
            data = self._request_json("GET", "/api/tags")
        except RuntimeError as exc:
            self._last_error = str(exc)
            self._log_error("ollama_list_models_failed", str(exc))
            return []
        models = data.get("models", [])
        if not isinstance(models, list):
            return []
        return [item for item in models if isinstance(item, dict)]

    def get_available_model_names(self) -> list[str]:
        names: set[str] = set()
        for model in self.list_models():
            for key in ("name", "model"):
                value = str(model.get(key, "")).strip()
                if value:
                    names.add(value)
        return sorted(names)

    def has_model(self, model_name: str) -> bool:
        expected = model_name.strip()
        if not expected:
            return False
        return expected in set(self.get_available_model_names())

    def generate(
        self,
        prompt: str,
        model: str | None = None,
        system: str | None = None,
        stream: bool = False,
        response_format: str | None = None,
        options: dict[str, Any] | None = None,
    ) -> ChatResponse:
        clean_prompt = prompt.strip()
        selected_model = (model or self.config.ollama_model).strip()
        if not clean_prompt:
            return ChatResponse(status=FeatureStatus.ERROR, message="Prompt cannot be empty.")
        if not selected_model:
            return ChatResponse(status=FeatureStatus.NOT_CONFIGURED, message="Ollama model is not configured.")
        if stream:
            return ChatResponse(
                status=FeatureStatus.ERROR,
                message="Streaming generation is not supported by this Jarvis client path yet.",
                data={"model": selected_model},
            )
        if not self.is_running():
            return ChatResponse(
                status=FeatureStatus.NOT_CONFIGURED,
                message=OLLAMA_OFFLINE_MESSAGE,
                data={"base_url": self.config.ollama_base_url, "model": selected_model, "error": self._last_error},
            )
        if not self.has_model(selected_model):
            return ChatResponse(
                status=FeatureStatus.NOT_CONFIGURED,
                message=f"Ollama model is not installed: {selected_model}",
                data={"model": selected_model, "available_models": self.get_available_model_names()},
            )

        payload: dict[str, Any] = {
            "model": selected_model,
            "prompt": clean_prompt,
            "stream": False,
        }
        if system:
            payload["system"] = system
        if response_format:
            payload["format"] = response_format
        if options:
            payload["options"] = options
        try:
            data = self._request_json("POST", "/api/generate", payload)
        except RuntimeError as exc:
            self._last_error = str(exc)
            self._log_error("ollama_generate_failed", str(exc))
            return ChatResponse(
                status=FeatureStatus.ERROR,
                message=f"Ollama generation failed: {exc}",
                data={"base_url": self.config.ollama_base_url, "model": selected_model},
            )

        response = str(data.get("response", "")).strip()
        if not response:
            return ChatResponse(status=FeatureStatus.ERROR, message="Ollama returned an empty response.", data=data)

        metadata = {
            key: value
            for key, value in data.items()
            if key not in {"response", "thinking", "context"}
        }
        result_data: dict[str, Any] = {"model": selected_model, "metadata": metadata}
        if self.config.show_model_thinking:
            result_data["thinking"] = data.get("thinking")
            result_data["context"] = data.get("context")
        return ChatResponse(status=FeatureStatus.WORKING, message=response, data=result_data)

    def generate_json(
        self,
        prompt: str,
        schema_hint: dict[str, Any] | str | None = None,
        model: str | None = None,
    ) -> ChatResponse:
        schema_text = ""
        if schema_hint:
            schema_text = f"\nReturn only JSON matching this hint: {json.dumps(schema_hint, ensure_ascii=False)}"
        response = self.generate(
            f"{prompt.strip()}{schema_text}",
            model=model,
            system="Return valid JSON only. Do not include markdown.",
            stream=False,
            response_format="json",
            options={"temperature": 0},
        )
        if response.status != FeatureStatus.WORKING:
            return response
        try:
            parsed = json.loads(response.message)
        except json.JSONDecodeError:
            return ChatResponse(
                status=FeatureStatus.ERROR,
                message="Ollama did not return valid JSON.",
                data={"raw_response": response.message, **response.data},
            )
        return ChatResponse(status=FeatureStatus.WORKING, message=response.message, data={**response.data, "json": parsed})

    def embed(self, text: str, model: str | None = None) -> ChatResponse:
        clean_text = text.strip()
        selected_model = (model or self.config.ai_model_roles.get("MEMORY_EMBEDDING", "")).strip()
        if not clean_text:
            return ChatResponse(status=FeatureStatus.ERROR, message="Embedding text cannot be empty.")
        if not selected_model:
            return ChatResponse(status=FeatureStatus.NOT_CONFIGURED, message="Embedding model is not configured.")
        if not self.is_running():
            return ChatResponse(
                status=FeatureStatus.NOT_CONFIGURED,
                message=OLLAMA_OFFLINE_MESSAGE,
                data={"base_url": self.config.ollama_base_url, "model": selected_model, "error": self._last_error},
            )
        if not self.has_model(selected_model):
            return ChatResponse(
                status=FeatureStatus.NOT_CONFIGURED,
                message=f"Ollama embedding model is not installed: {selected_model}",
                data={"model": selected_model, "available_models": self.get_available_model_names()},
            )
        try:
            data = self._request_json("POST", "/api/embed", {"model": selected_model, "input": clean_text})
        except RuntimeError as exc:
            self._last_error = str(exc)
            self._log_error("ollama_embed_failed", str(exc))
            return ChatResponse(
                status=FeatureStatus.NOT_CONFIGURED,
                message=f"Ollama embedding endpoint is not configured or failed: {exc}",
                data={"base_url": self.config.ollama_base_url, "model": selected_model},
            )
        vector = self._extract_embedding_vector(data)
        if vector is None:
            return ChatResponse(
                status=FeatureStatus.ERROR,
                message="Ollama returned no usable embedding vector.",
                data={"model": selected_model},
            )
        return ChatResponse(
            status=FeatureStatus.WORKING,
            message="Embedding generated.",
            data={"model": selected_model, "embedding": vector, "dimensions": len(vector)},
        )

    def generate_with_images(
        self,
        prompt: str,
        images_base64: list[str],
        model: str | None = None,
    ) -> ChatResponse:
        clean_prompt = prompt.strip()
        selected_model = (model or self.config.ai_model_roles.get("VISION_SCREEN", "")).strip()
        clean_images = [image.strip() for image in images_base64 if image.strip()]
        if not clean_prompt:
            return ChatResponse(status=FeatureStatus.ERROR, message="Prompt cannot be empty.")
        if not clean_images:
            return ChatResponse(status=FeatureStatus.ERROR, message="At least one image is required.")
        if not selected_model:
            return ChatResponse(status=FeatureStatus.NOT_CONFIGURED, message="Vision model is not configured.")
        if not self.is_running():
            return ChatResponse(
                status=FeatureStatus.NOT_CONFIGURED,
                message=OLLAMA_OFFLINE_MESSAGE,
                data={"base_url": self.config.ollama_base_url, "model": selected_model, "error": self._last_error},
            )
        if not self.has_model(selected_model):
            return ChatResponse(
                status=FeatureStatus.NOT_CONFIGURED,
                message=f"Ollama vision model is not installed: {selected_model}",
                data={"model": selected_model, "available_models": self.get_available_model_names()},
            )

        try:
            data = self._request_json(
                "POST",
                "/api/generate",
                {"model": selected_model, "prompt": clean_prompt, "images": clean_images, "stream": False},
            )
        except RuntimeError as exc:
            generate_error = str(exc)
            self._last_error = generate_error
            self._log_error("ollama_vision_generate_failed", generate_error)
            try:
                data = self._request_json(
                    "POST",
                    "/api/chat",
                    {
                        "model": selected_model,
                        "messages": [{"role": "user", "content": clean_prompt, "images": clean_images}],
                        "stream": False,
                    },
                )
            except RuntimeError as chat_exc:
                chat_error = str(chat_exc)
                self._last_error = chat_error
                self._log_error("ollama_vision_chat_failed", chat_error)
                return ChatResponse(
                    status=FeatureStatus.NOT_CONFIGURED,
                    message=(
                        "Ollama vision workflow is not configured or failed. "
                        f"/api/generate: {generate_error}; /api/chat: {chat_error}"
                    ),
                    data={
                        "base_url": self.config.ollama_base_url,
                        "model": selected_model,
                        "generate_error": generate_error,
                        "chat_error": chat_error,
                    },
                )

        response = self._extract_generation_text(data)
        if not response:
            return ChatResponse(
                status=FeatureStatus.ERROR,
                message="Ollama returned an empty vision response.",
                data={"model": selected_model},
            )
        metadata = {
            key: value
            for key, value in data.items()
            if key not in {"response", "message", "thinking", "context", "images"}
        }
        result_data: dict[str, Any] = {"model": selected_model, "metadata": metadata}
        if self.config.show_model_thinking:
            result_data["thinking"] = data.get("thinking")
            result_data["context"] = data.get("context")
        return ChatResponse(status=FeatureStatus.WORKING, message=response, data=result_data)

    def test_generate(self) -> dict[str, Any]:
        result = self.generate("Respond with one short word: OK", model=self.config.ollama_model)
        return {
            "status": result.status.value,
            "message": result.message,
            "model": result.data.get("model", self.config.ollama_model),
            "working": result.status == FeatureStatus.WORKING,
        }

    def warm_model(self, model: str, keep_alive: str = "10m") -> dict[str, Any]:
        selected = model.strip()
        if not selected:
            return {"working": False, "status": FeatureStatus.NOT_CONFIGURED.value, "message": "Model is empty."}
        try:
            self._request_json(
                "POST",
                "/api/generate",
                {"model": selected, "prompt": "", "stream": False, "keep_alive": keep_alive},
            )
        except RuntimeError as exc:
            return {"working": False, "status": FeatureStatus.ERROR.value, "model": selected, "message": str(exc)}
        return {"working": True, "status": FeatureStatus.WORKING.value, "model": selected, "keep_alive": keep_alive}

    def get_model_status(self) -> dict[str, Any]:
        names = self.get_available_model_names()
        running = bool(names) or self.is_running()
        main_model = self.config.ollama_model
        return {
            "base_url": self.config.ollama_base_url,
            "running": running,
            "installed_model_count": len(names),
            "installed_models": names,
            "configured_main_model": main_model,
            "main_model_installed": main_model in names,
            "last_error": self._last_error,
        }

    def health_check(self) -> HealthCheck:
        status = self.get_model_status()
        if not status["running"]:
            return HealthCheck(
                name="ollama",
                status=FeatureStatus.NOT_CONFIGURED,
                message=OLLAMA_OFFLINE_MESSAGE,
                details=status,
            )
        if status["main_model_installed"]:
            return HealthCheck(
                name="ollama",
                status=FeatureStatus.WORKING,
                message="Ollama is reachable and the configured main model is installed.",
                details=status,
            )
        return HealthCheck(
            name="ollama",
            status=FeatureStatus.NOT_CONFIGURED,
            message="Ollama is reachable, but the configured main model is not installed.",
            details=status,
        )

    def chat(self, user_message: str) -> ChatResponse:
        return self.generate(
            user_message,
            model=self.config.ollama_model,
            system=(
                "You are Jarvis, a local-first AI system assistant for Windows. "
                "Be short, practical, calm, and honest. Do not invent tool results."
            ),
            stream=False,
        )

    def _request_json(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        base_url = self.config.ollama_base_url.rstrip("/")
        if not base_url:
            raise RuntimeError("Ollama base URL is not configured.")
        url = f"{base_url}{path}"
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=body,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=self.config.ollama_timeout_seconds) as response:
                raw = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            try:
                raw_error = exc.read().decode("utf-8", errors="replace")
            except OSError:
                raw_error = ""
            body = raw_error.strip().replace("\r", " ").replace("\n", " ")[:700]
            detail = f"HTTP {exc.code} {exc.reason}".strip()
            if body:
                detail = f"{detail}: {body}"
            raise RuntimeError(detail) from exc
        except TimeoutError as exc:
            raise RuntimeError(f"Ollama request timed out after {self.config.ollama_timeout_seconds} seconds.") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(str(exc)) from exc
        except OSError as exc:
            raise RuntimeError(str(exc)) from exc
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise RuntimeError("Invalid JSON from Ollama.") from exc
        if not isinstance(data, dict):
            raise RuntimeError("Unexpected JSON shape from Ollama.")
        return data

    def _extract_embedding_vector(self, data: dict[str, Any]) -> list[float] | None:
        embedding = data.get("embedding")
        if isinstance(embedding, list) and all(isinstance(item, int | float) for item in embedding):
            return [float(item) for item in embedding]
        embeddings = data.get("embeddings")
        if (
            isinstance(embeddings, list)
            and embeddings
            and isinstance(embeddings[0], list)
            and all(isinstance(item, int | float) for item in embeddings[0])
        ):
            return [float(item) for item in embeddings[0]]
        return None

    def _extract_generation_text(self, data: dict[str, Any]) -> str:
        response = str(data.get("response", "")).strip()
        if response:
            return response
        message = data.get("message")
        if isinstance(message, dict):
            return str(message.get("content", "")).strip()
        return ""

    def _log_error(self, event: str, error: str) -> None:
        if self.logger is not None and hasattr(self.logger, "error"):
            self.logger.error({"event": event, "error": error, "base_url": self.config.ollama_base_url})
