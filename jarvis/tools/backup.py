from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from jarvis.backend.action_types import ActionStatus, ToolExecution
from jarvis.backend.file_manager import FileManagerBlocked, FileManagerError, SafeFileManager
from jarvis.backend.status import FeatureStatus
from jarvis.backend.tool_registry import ToolContext


def _manager(context: ToolContext) -> SafeFileManager:
    if context.file_manager is None:
        raise FileManagerError("File manager is not available.")
    return context.file_manager


def backup_create_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        manager = _manager(context)
        path = manager.resolve_allowed(args.get("path", ""), must_exist=True)
        data = manager.backup_folder(path) if path.is_dir() else manager.backup_file(path)
    except FileManagerBlocked as exc:
        return ToolExecution(status=ActionStatus.BLOCKED, message=str(exc), data={"module": "backup"})
    except FileManagerError as exc:
        return ToolExecution.error(str(exc), data={"module": "backup"})
    return ToolExecution.success(
        "Backup created.",
        data=data,
        reversible=True,
        verification={"verified": True, "path": data.get("path"), "confirmed": bool(args.get("__confirmed"))},
    )


def backup_restore_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        manager = _manager(context)
        backup = manager.resolve_allowed(args.get("backup_path", ""), must_exist=True)
        destination_value = str(args.get("destination", "")).strip()
        if not destination_value:
            return ToolExecution.error("Missing required argument: destination")
        if backup.suffix.lower() == ".zip" and not bool(args.get("extract_zip", False)):
            return ToolExecution.not_configured(
                "ZIP/folder backup restore is not enabled unless extract_zip=true is provided.",
                data={"capability_status": FeatureStatus.PARTIAL.value, "backup_path": str(backup)},
            )
        if backup.suffix.lower() == ".zip":
            data = manager.extract_zip(backup, destination_value)
            return ToolExecution.success(
                "ZIP backup extracted.",
                data=data,
                verification={"verified": True, "confirmed": bool(args.get("__confirmed"))},
            )
        destination = manager.resolve_allowed(destination_value, must_exist=False)
        if destination.exists() and destination.is_dir():
            destination = destination / backup.name
            destination = manager.resolve_allowed(destination, must_exist=False)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(backup, destination)
    except FileManagerBlocked as exc:
        return ToolExecution(status=ActionStatus.BLOCKED, message=str(exc), data={"module": "backup"})
    except FileManagerError as exc:
        return ToolExecution.error(str(exc), data={"module": "backup"})
    return ToolExecution.success(
        "Backup restored.",
        data={"backup_path": str(backup), "destination": str(destination)},
        verification={"verified": True, "confirmed": bool(args.get("__confirmed"))},
    )
