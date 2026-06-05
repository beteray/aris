from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from jarvis.backend.logger import JsonlLogger
from jarvis.backend.safety import SensitivityLevel, detect_sensitive_content


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class Note:
    id: int
    title: str
    content: str
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "content": self.content,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass(frozen=True)
class MemoryEntry:
    id: int
    type: str
    title: str
    content: str
    source: str
    confidence: float
    usage_count: int
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type,
            "title": self.title,
            "content": self.content,
            "source": self.source,
            "confidence": self.confidence,
            "usage_count": self.usage_count,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class MemoryStore:
    def __init__(self, db_path: Path, logger: JsonlLogger | None = None) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.logger = logger
        self._ensure_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
        finally:
            connection.close()

    def _ensure_schema(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    source TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    usage_count INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            connection.commit()

    def create_note(self, title: str, content: str) -> Note:
        clean_title = title.strip() or "Untitled note"
        clean_content = content.strip()
        if not clean_content:
            raise ValueError("Note content cannot be empty.")
        finding = detect_sensitive_content(clean_content)
        if finding.level == SensitivityLevel.SEVERE_SECRET:
            raise ValueError("Refusing to store severe secret-looking content in plaintext note memory.")
        now = utc_now()
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO notes (title, content, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (clean_title, clean_content, now, now),
            )
            connection.commit()
            note_id = int(cursor.lastrowid)
        note = Note(note_id, clean_title, clean_content, now, now)
        if self.logger is not None:
            self.logger.memory({"event": "note_created", "note_id": note.id, "title": note.title})
        return note

    def list_notes(self, limit: int = 20) -> list[Note]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, title, content, created_at, updated_at
                FROM notes
                ORDER BY id DESC
                LIMIT ?
                """,
                (max(1, min(limit, 100)),),
            ).fetchall()
        return [
            Note(
                id=int(row["id"]),
                title=str(row["title"]),
                content=str(row["content"]),
                created_at=str(row["created_at"]),
                updated_at=str(row["updated_at"]),
            )
            for row in rows
        ]

    def delete_note(self, note_id: int) -> bool:
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM notes WHERE id = ?", (note_id,))
            connection.commit()
            deleted = cursor.rowcount > 0
        if deleted and self.logger is not None:
            self.logger.memory({"event": "note_deleted", "note_id": note_id})
        return deleted

    def health_check(self) -> bool:
        with self._connect() as connection:
            connection.execute("SELECT COUNT(*) FROM notes").fetchone()
            connection.execute("SELECT COUNT(*) FROM memories").fetchone()
        return True

    def create_memory(
        self,
        memory_type: str,
        title: str,
        content: str,
        source: str = "runtime",
        confidence: float = 0.7,
    ) -> MemoryEntry:
        clean_type = memory_type.strip() or "generic"
        clean_title = title.strip() or clean_type
        clean_content = content.strip()
        if not clean_content:
            raise ValueError("Memory content cannot be empty.")
        finding = detect_sensitive_content(clean_content)
        if finding.level == SensitivityLevel.SEVERE_SECRET:
            raise ValueError("Refusing to store severe secret-looking content in plaintext memory.")
        now = utc_now()
        bounded_confidence = max(0.0, min(float(confidence), 1.0))
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO memories (type, title, content, source, confidence, usage_count, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (clean_type, clean_title, clean_content, source, bounded_confidence, 0, now, now),
            )
            connection.commit()
            memory_id = int(cursor.lastrowid)
        entry = MemoryEntry(
            id=memory_id,
            type=clean_type,
            title=clean_title,
            content=clean_content,
            source=source,
            confidence=bounded_confidence,
            usage_count=0,
            created_at=now,
            updated_at=now,
        )
        if self.logger is not None:
            self.logger.memory({"event": "memory_created", "memory": entry.to_dict()})
        return entry

    def read_memory(self, memory_id: int) -> MemoryEntry | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id, type, title, content, source, confidence, usage_count, created_at, updated_at
                FROM memories WHERE id = ?
                """,
                (memory_id,),
            ).fetchone()
        return None if row is None else self._memory_from_row(row)

    def list_memories(self, memory_type: str | None = None, limit: int = 50) -> list[MemoryEntry]:
        with self._connect() as connection:
            if memory_type:
                rows = connection.execute(
                    """
                    SELECT id, type, title, content, source, confidence, usage_count, created_at, updated_at
                    FROM memories WHERE type = ?
                    ORDER BY id DESC LIMIT ?
                    """,
                    (memory_type, max(1, min(limit, 200))),
                ).fetchall()
            else:
                rows = connection.execute(
                    """
                    SELECT id, type, title, content, source, confidence, usage_count, created_at, updated_at
                    FROM memories ORDER BY id DESC LIMIT ?
                    """,
                    (max(1, min(limit, 200)),),
                ).fetchall()
        return [self._memory_from_row(row) for row in rows]

    def update_memory(self, memory_id: int, title: str | None = None, content: str | None = None) -> MemoryEntry:
        existing = self.read_memory(memory_id)
        if existing is None:
            raise KeyError(f"Memory not found: {memory_id}")
        new_title = existing.title if title is None else title.strip() or existing.title
        new_content = existing.content if content is None else content.strip()
        finding = detect_sensitive_content(new_content)
        if finding.level == SensitivityLevel.SEVERE_SECRET:
            raise ValueError("Refusing to store severe secret-looking content in plaintext memory.")
        now = utc_now()
        with self._connect() as connection:
            connection.execute(
                "UPDATE memories SET title = ?, content = ?, updated_at = ? WHERE id = ?",
                (new_title, new_content, now, memory_id),
            )
            connection.commit()
        updated = self.read_memory(memory_id)
        if updated is None:
            raise KeyError(f"Memory not found after update: {memory_id}")
        if self.logger is not None:
            self.logger.memory({"event": "memory_updated", "memory": updated.to_dict()})
        return updated

    def delete_memory(self, memory_id: int) -> bool:
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            connection.commit()
            deleted = cursor.rowcount > 0
        if deleted and self.logger is not None:
            self.logger.memory({"event": "memory_deleted", "memory_id": memory_id})
        return deleted

    def update_memory_confidence(self, memory_id: int, success: bool) -> MemoryEntry:
        existing = self.read_memory(memory_id)
        if existing is None:
            raise KeyError(f"Memory not found: {memory_id}")
        delta = 0.05 if success else -0.1
        new_confidence = max(0.0, min(existing.confidence + delta, 1.0))
        now = utc_now()
        with self._connect() as connection:
            connection.execute(
                "UPDATE memories SET confidence = ?, usage_count = ?, updated_at = ? WHERE id = ?",
                (new_confidence, existing.usage_count + 1, now, memory_id),
            )
            connection.commit()
        updated = self.read_memory(memory_id)
        if updated is None:
            raise KeyError(f"Memory not found after confidence update: {memory_id}")
        if self.logger is not None:
            self.logger.memory({"event": "memory_confidence_updated", "memory": updated.to_dict(), "success": success})
        return updated

    def _memory_from_row(self, row: sqlite3.Row) -> MemoryEntry:
        return MemoryEntry(
            id=int(row["id"]),
            type=str(row["type"]),
            title=str(row["title"]),
            content=str(row["content"]),
            source=str(row["source"]),
            confidence=float(row["confidence"]),
            usage_count=int(row["usage_count"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )
