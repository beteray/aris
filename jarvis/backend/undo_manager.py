from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
import shutil
from typing import Any

from jarvis.backend.action_types import ActionResult, ActionStatus, ToolExecution
from jarvis.backend.logger import JsonlLogger
from jarvis.backend.memory import MemoryStore
from jarvis.backend.status import FeatureStatus, HealthCheck


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class UndoRecord:
    id: str
    tool_name: str
    label: str
    payload: dict[str, Any]
    created_at: str = field(default_factory=_now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "tool_name": self.tool_name,
            "label": self.label,
            "payload": self.payload,
            "created_at": self.created_at,
        }


class UndoManager:
    def __init__(self, memory: MemoryStore, logger: JsonlLogger | None = None) -> None:
        self.memory = memory
        self.logger = logger
        self._stack: list[UndoRecord] = []

    def record_action_result(self, result: ActionResult) -> UndoRecord | None:
        if result.status != ActionStatus.SUCCESS or not result.reversible:
            return None
        undo_payload = result.data.get("undo")
        if isinstance(undo_payload, dict):
            record = UndoRecord(
                id=result.action_id,
                tool_name=result.tool_name,
                label=str(undo_payload.get("label", f"Undo {result.tool_name}")),
                payload=undo_payload,
            )
            self._stack.append(record)
            if self.logger is not None:
                self.logger.action({"event": "undo_recorded", "record": record.to_dict()})
            return record
        if result.tool_name == "notes.create":
            note = result.data.get("note", {})
            note_id = note.get("id") if isinstance(note, dict) else None
            if note_id is None:
                return None
            record = UndoRecord(
                id=result.action_id,
                tool_name=result.tool_name,
                label=f"Delete note #{note_id}",
                payload={"note_id": int(note_id)},
            )
            self._stack.append(record)
            if self.logger is not None:
                self.logger.action({"event": "undo_recorded", "record": record.to_dict()})
            return record
        return None

    def undo_last(self) -> ToolExecution:
        if not self._stack:
            return ToolExecution.error("Nothing reversible to undo.")
        record = self._stack.pop()
        if record.tool_name == "notes.create":
            note_id = int(record.payload["note_id"])
            deleted = self.memory.delete_note(note_id)
            if not deleted:
                return ToolExecution.error(f"Could not undo note #{note_id}; note no longer exists.")
            if self.logger is not None:
                self.logger.action({"event": "undo_completed", "record": record.to_dict()})
            return ToolExecution.success(
                f"Undid: {record.label}.",
                data={"undone": record.to_dict()},
                verification={"verified": True, "note_deleted": note_id},
            )
        if record.tool_name.startswith("files."):
            return self._undo_file_record(record)
        return ToolExecution.error(f"Undo is not implemented for {record.tool_name}.")

    def peek(self) -> UndoRecord | None:
        return self._stack[-1] if self._stack else None

    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name="undo_manager",
            status=FeatureStatus.WORKING,
            message=f"{len(self._stack)} reversible actions available.",
            details={"available": len(self._stack)},
        )

    def _undo_file_record(self, record: UndoRecord) -> ToolExecution:
        op = str(record.payload.get("op", ""))
        try:
            if op in {"delete_created", "delete_empty_dir"}:
                path = Path(str(record.payload["path"]))
                if not path.exists():
                    return ToolExecution.error(f"Cannot undo; path no longer exists: {path}")
                if path.is_dir():
                    if op == "delete_empty_dir":
                        path.rmdir()
                    else:
                        shutil.rmtree(path)
                else:
                    path.unlink()
                return ToolExecution.success(
                    f"Undid: {record.label}.",
                    data={"undone": record.to_dict()},
                    verification={"verified": True, "path_removed": str(path)},
                )
            if op == "move_path":
                source = Path(str(record.payload["from"]))
                destination = Path(str(record.payload["to"]))
                if not source.exists():
                    return ToolExecution.error(f"Cannot undo; source no longer exists: {source}")
                if destination.exists():
                    return ToolExecution.error(f"Cannot undo; destination already exists: {destination}")
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(source), str(destination))
                return ToolExecution.success(
                    f"Undid: {record.label}.",
                    data={"undone": record.to_dict()},
                    verification={"verified": True, "restored_path": str(destination)},
                )
            if op == "restore_backup":
                backup = Path(str(record.payload["backup_path"]))
                target = Path(str(record.payload["target_path"]))
                if not backup.exists():
                    return ToolExecution.error(f"Cannot undo; backup no longer exists: {backup}")
                shutil.copy2(backup, target)
                return ToolExecution.success(
                    f"Undid: {record.label}.",
                    data={"undone": record.to_dict()},
                    verification={"verified": True, "restored_path": str(target)},
                )
        except OSError as exc:
            return ToolExecution.error(f"Undo failed: {exc}")
        return ToolExecution.error(f"Undo is not implemented for file operation: {op}.")
