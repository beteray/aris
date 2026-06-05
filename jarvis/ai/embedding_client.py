from __future__ import annotations

import json
import math
import sqlite3
from dataclasses import dataclass
from typing import Any

from jarvis.ai.ollama_client import OllamaClient
from jarvis.backend.memory import MemoryStore, utc_now
from jarvis.backend.safety import SensitivityLevel, detect_sensitive_content
from jarvis.backend.status import FeatureStatus


@dataclass(frozen=True)
class EmbeddingResult:
    status: FeatureStatus
    message: str
    data: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"status": self.status.value, "message": self.message, "data": self.data}


class EmbeddingClient:
    def __init__(self, memory: MemoryStore, ollama: OllamaClient) -> None:
        self.memory = memory
        self.ollama = ollama
        self._ensure_schema()

    def embed_text(self, text: str) -> EmbeddingResult:
        clean_text = text.strip()
        if not clean_text:
            return EmbeddingResult(FeatureStatus.ERROR, "Embedding text cannot be empty.", {})
        finding = detect_sensitive_content(clean_text)
        if finding.level == SensitivityLevel.SEVERE_SECRET:
            return EmbeddingResult(
                FeatureStatus.NOT_CONFIGURED,
                "Refusing to embed severe secret-looking content.",
                {"sensitivity": finding.level.value, "reasons": finding.reasons},
            )
        route = self.ollama.config.ai_model_roles.get("MEMORY_EMBEDDING", "")
        response = self.ollama.embed(clean_text, model=route)
        if response.status != FeatureStatus.WORKING:
            return EmbeddingResult(response.status, response.message, response.data)
        return EmbeddingResult(
            FeatureStatus.WORKING,
            "Embedding generated.",
            {
                "embedding": response.data["embedding"],
                "model": response.data.get("model"),
                "dimensions": response.data.get("dimensions"),
            },
        )

    def cosine_similarity(self, a: list[float], b: list[float]) -> float:
        if not a or not b or len(a) != len(b):
            return 0.0
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(y * y for y in b))
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot / (norm_a * norm_b)

    def store_memory_embedding(self, memory_id: int, text: str) -> EmbeddingResult:
        memory = self.memory.read_memory(memory_id)
        if memory is None:
            return EmbeddingResult(FeatureStatus.ERROR, f"Memory not found: {memory_id}", {})
        embedding = self.embed_text(text)
        if embedding.status != FeatureStatus.WORKING:
            return embedding
        vector = embedding.data["embedding"]
        with self.memory._connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO memory_embeddings (memory_id, model, text, embedding_json, dimensions, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    memory_id,
                    str(embedding.data.get("model", "")),
                    text.strip(),
                    json.dumps(vector),
                    len(vector),
                    utc_now(),
                ),
            )
            connection.commit()
        return EmbeddingResult(
            FeatureStatus.WORKING,
            "Memory embedding stored.",
            {"memory_id": memory_id, "dimensions": len(vector), "model": embedding.data.get("model")},
        )

    def search_memory(self, query: str, limit: int = 5) -> EmbeddingResult:
        query_embedding = self.embed_text(query)
        if query_embedding.status != FeatureStatus.WORKING:
            return query_embedding
        query_vector = query_embedding.data["embedding"]
        with self.memory._connect() as connection:
            rows = connection.execute(
                """
                SELECT e.memory_id, e.text, e.embedding_json, m.type, m.title, m.content
                FROM memory_embeddings e
                JOIN memories m ON m.id = e.memory_id
                """
            ).fetchall()
        results: list[dict[str, Any]] = []
        for row in rows:
            try:
                vector = json.loads(str(row["embedding_json"]))
            except json.JSONDecodeError:
                continue
            if not isinstance(vector, list):
                continue
            score = self.cosine_similarity(query_vector, [float(item) for item in vector])
            results.append(
                {
                    "memory_id": int(row["memory_id"]),
                    "score": score,
                    "type": str(row["type"]),
                    "title": str(row["title"]),
                    "snippet": str(row["content"])[:240],
                }
            )
        results.sort(key=lambda item: item["score"], reverse=True)
        return EmbeddingResult(
            FeatureStatus.WORKING,
            "Memory embedding search completed.",
            {"query": query, "results": results[: max(1, min(limit, 25))]},
        )

    def health_status(self) -> dict[str, Any]:
        route = self.ollama.config.ai_model_roles.get("MEMORY_EMBEDDING", "")
        installed = self.ollama.has_model(route) if route else False
        with self.memory._connect() as connection:
            count = int(connection.execute("SELECT COUNT(*) FROM memory_embeddings").fetchone()[0])
        status = FeatureStatus.PARTIAL if installed else FeatureStatus.NOT_CONFIGURED
        return {
            "status": status.value,
            "configured_model": route,
            "model_installed": installed,
            "stored_embeddings": count,
            "message": (
                "Memory embedding store/search is available."
                if installed
                else "Memory embedding model is missing or Ollama is offline."
            ),
        }

    def _ensure_schema(self) -> None:
        with self.memory._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS memory_embeddings (
                    memory_id INTEGER PRIMARY KEY,
                    model TEXT NOT NULL,
                    text TEXT NOT NULL,
                    embedding_json TEXT NOT NULL,
                    dimensions INTEGER NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(memory_id) REFERENCES memories(id) ON DELETE CASCADE
                )
                """
            )
            connection.commit()
