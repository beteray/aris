from __future__ import annotations

import os
import shutil
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from jarvis.backend.config import JarvisConfig
from jarvis.backend.logger import JsonlLogger
from jarvis.backend.safety import SensitivityLevel, detect_sensitive_content
from jarvis.backend.status import FeatureStatus, HealthCheck


class FileManagerError(Exception):
    pass


class FileManagerBlocked(FileManagerError):
    pass


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")


def _is_under(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


@dataclass(frozen=True)
class FileEntry:
    path: str
    name: str
    is_dir: bool
    size_bytes: int
    modified_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "name": self.name,
            "is_dir": self.is_dir,
            "size_bytes": self.size_bytes,
            "modified_at": self.modified_at,
        }


class SafeFileManager:
    BLOCKED_PARTS = {
        "$recycle.bin",
        "windows",
        "system32",
        "syswow64",
        "program files",
        "program files (x86)",
        "programdata",
        ".ssh",
        ".gnupg",
        "microsoft\\credentials",
        "microsoft\\protect",
    }

    def __init__(self, config: JarvisConfig, logger: JsonlLogger | None = None) -> None:
        self.config = config
        self.logger = logger

    @property
    def recycle_dir(self) -> Path:
        path = self.config.data_dir / "file_manager_recycle"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def backup_dir(self) -> Path:
        path = self.config.data_dir / "file_backups"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def allowed_roots(self) -> list[Path]:
        roots: list[Path] = []
        for folder in [*self.config.allowed_folders, self.config.root_dir]:
            resolved = folder.expanduser().resolve(strict=False)
            if resolved not in roots:
                roots.append(resolved)
        return roots

    def list_allowed_folders(self) -> dict[str, Any]:
        folders = [
            {"path": str(root), "exists": root.exists(), "is_dir": root.is_dir() if root.exists() else False}
            for root in self.allowed_roots()
        ]
        return {"allowed_folders": folders, "count": len(folders)}

    def list_folder(self, folder: str | Path, limit: int = 200) -> dict[str, Any]:
        path = self.resolve_allowed(folder, must_exist=True)
        if not path.is_dir():
            raise FileManagerError(f"Path is not a folder: {path}")
        entries = [self._entry(child).to_dict() for child in sorted(path.iterdir(), key=lambda item: item.name.lower())[: max(1, min(limit, 1000))]]
        return {"folder": str(path), "entries": entries, "count": len(entries)}

    def search_files(self, query: str, folder: str | Path | None = None, limit: int = 50) -> dict[str, Any]:
        clean_query = query.strip().lower()
        if not clean_query:
            raise FileManagerError("Search query cannot be empty.")
        roots = [self.resolve_allowed(folder, must_exist=True)] if folder else [root for root in self.allowed_roots() if root.exists()]
        results: list[dict[str, Any]] = []
        for path in self._walk_roots(roots):
            if clean_query in path.name.lower():
                results.append(self._entry(path).to_dict())
                if len(results) >= max(1, min(limit, 500)):
                    break
        return {"query": query, "results": results, "count": len(results)}

    def file_info(self, path_value: str | Path) -> dict[str, Any]:
        path = self.resolve_allowed(path_value, must_exist=True)
        entry = self._entry(path).to_dict()
        entry["extension"] = path.suffix
        entry["parent"] = str(path.parent)
        return {"file": entry}

    def preview_text_file(self, path_value: str | Path, max_chars: int = 4000) -> dict[str, Any]:
        path = self.resolve_allowed(path_value, must_exist=True)
        if not path.is_file():
            raise FileManagerError(f"Path is not a file: {path}")
        if path.stat().st_size > 1_000_000:
            raise FileManagerError("Refusing to preview text file larger than 1 MB.")
        text = path.read_text(encoding="utf-8", errors="replace")[: max(1, min(max_chars, 20_000))]
        return {"path": str(path), "preview": text, "truncated": len(text) >= max_chars}

    def find_large_files(self, folder: str | Path | None = None, min_bytes: int = 10_000_000, limit: int = 50) -> dict[str, Any]:
        roots = [self.resolve_allowed(folder, must_exist=True)] if folder else [root for root in self.allowed_roots() if root.exists()]
        results = [
            self._entry(path).to_dict()
            for path in self._walk_roots(roots)
            if path.is_file() and path.stat().st_size >= max(0, min_bytes)
        ]
        results.sort(key=lambda item: int(item["size_bytes"]), reverse=True)
        return {"min_bytes": min_bytes, "results": results[: max(1, min(limit, 500))], "count": min(len(results), limit)}

    def find_recent_files(self, folder: str | Path | None = None, days: int = 7, limit: int = 50) -> dict[str, Any]:
        roots = [self.resolve_allowed(folder, must_exist=True)] if folder else [root for root in self.allowed_roots() if root.exists()]
        cutoff = datetime.now(timezone.utc).timestamp() - max(1, min(days, 3650)) * 86400
        results = [self._entry(path).to_dict() for path in self._walk_roots(roots) if path.is_file() and path.stat().st_mtime >= cutoff]
        results.sort(key=lambda item: str(item["modified_at"]), reverse=True)
        return {"days": days, "results": results[: max(1, min(limit, 500))], "count": min(len(results), limit)}

    def calculate_folder_size(self, folder: str | Path, max_files: int = 5000) -> dict[str, Any]:
        path = self.resolve_allowed(folder, must_exist=True)
        if not path.is_dir():
            raise FileManagerError(f"Path is not a folder: {path}")
        total = 0
        count = 0
        truncated = False
        for child in self._walk_roots([path]):
            if child.is_file():
                count += 1
                total += child.stat().st_size
                if count >= max_files:
                    truncated = True
                    break
        return {"folder": str(path), "size_bytes": total, "file_count": count, "truncated": truncated}

    def create_folder(self, path_value: str | Path) -> dict[str, Any]:
        path = self.resolve_allowed(path_value, must_exist=False)
        path.mkdir(parents=True, exist_ok=False)
        return {"path": str(path), "undo": {"op": "delete_empty_dir", "path": str(path), "label": f"Remove folder {path.name}"}}

    def create_text_file(self, path_value: str | Path, content: str) -> dict[str, Any]:
        path = self.resolve_allowed(path_value, must_exist=False)
        if path.exists():
            raise FileManagerError(f"File already exists: {path}")
        self._block_secret_content(content)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return {"path": str(path), "undo": {"op": "delete_created", "path": str(path), "label": f"Delete file {path.name}"}}

    def rename_file(self, path_value: str | Path, new_name: str) -> dict[str, Any]:
        path = self.resolve_allowed(path_value, must_exist=True)
        clean_name = Path(new_name).name
        if not clean_name:
            raise FileManagerError("New name cannot be empty.")
        target = self.resolve_allowed(path.parent / clean_name, must_exist=False)
        if target.exists():
            raise FileManagerError(f"Target already exists: {target}")
        path.rename(target)
        return {"old_path": str(path), "path": str(target), "undo": {"op": "move_path", "from": str(target), "to": str(path), "label": f"Rename {target.name} back"}}

    def copy_file(self, source_value: str | Path, destination_value: str | Path) -> dict[str, Any]:
        source = self.resolve_allowed(source_value, must_exist=True)
        destination = self.resolve_allowed(destination_value, must_exist=False)
        if destination.exists():
            raise FileManagerError(f"Destination already exists: {destination}")
        if source.is_dir():
            shutil.copytree(source, destination)
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
        return {"source": str(source), "path": str(destination), "undo": {"op": "delete_created", "path": str(destination), "label": f"Delete copied path {destination.name}"}}

    def move_file(self, source_value: str | Path, destination_value: str | Path) -> dict[str, Any]:
        source = self.resolve_allowed(source_value, must_exist=True)
        destination = self.resolve_allowed(destination_value, must_exist=False)
        if destination.exists():
            raise FileManagerError(f"Destination already exists: {destination}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), str(destination))
        return {"old_path": str(source), "path": str(destination), "undo": {"op": "move_path", "from": str(destination), "to": str(source), "label": f"Move {destination.name} back"}}

    def create_zip(self, source_value: str | Path, destination_zip_value: str | Path) -> dict[str, Any]:
        source = self.resolve_allowed(source_value, must_exist=True)
        destination = self.resolve_allowed(destination_zip_value, must_exist=False)
        if destination.suffix.lower() != ".zip":
            raise FileManagerError("Destination must end with .zip.")
        if destination.exists():
            raise FileManagerError(f"ZIP already exists: {destination}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            if source.is_file():
                archive.write(source, arcname=source.name)
            else:
                for path in self._walk_roots([source]):
                    if path.is_file():
                        archive.write(path, arcname=path.relative_to(source))
        return {"source": str(source), "path": str(destination), "undo": {"op": "delete_created", "path": str(destination), "label": f"Delete ZIP {destination.name}"}}

    def extract_zip(self, zip_value: str | Path, destination_folder_value: str | Path) -> dict[str, Any]:
        source = self.resolve_allowed(zip_value, must_exist=True)
        destination = self.resolve_allowed(destination_folder_value, must_exist=False)
        if source.suffix.lower() != ".zip":
            raise FileManagerError("Source must be a .zip file.")
        destination.mkdir(parents=True, exist_ok=True)
        extracted: list[str] = []
        with zipfile.ZipFile(source, "r") as archive:
            for member in archive.infolist():
                target = (destination / member.filename).resolve(strict=False)
                if not _is_under(target, destination.resolve(strict=False)):
                    raise FileManagerBlocked("ZIP contains an unsafe path traversal entry.")
                archive.extract(member, destination)
                extracted.append(str(target))
        return {"zip": str(source), "destination": str(destination), "extracted": extracted}

    def organize_folder_simulation(self, folder: str | Path, forbid_delete: bool = True) -> dict[str, Any]:
        path = self.resolve_allowed(folder, must_exist=True)
        if not path.is_dir():
            raise FileManagerError(f"Path is not a folder: {path}")
        plan: list[dict[str, Any]] = []
        buckets = {"Images": {".png", ".jpg", ".jpeg", ".gif", ".webp"}, "Documents": {".pdf", ".doc", ".docx", ".txt", ".md"}, "Archives": {".zip", ".7z", ".rar"}}
        for child in sorted(path.iterdir(), key=lambda item: item.name.lower()):
            if child.is_dir():
                continue
            for bucket, extensions in buckets.items():
                if child.suffix.lower() in extensions:
                    plan.append({"action": "move", "source": str(child), "destination": str(path / bucket / child.name)})
                    break
        return {"folder": str(path), "dry_run": True, "forbid_delete": forbid_delete, "planned_actions": plan}

    def backup_file(self, path_value: str | Path) -> dict[str, Any]:
        source = self.resolve_allowed(path_value, must_exist=True)
        if not source.is_file():
            raise FileManagerError(f"Path is not a file: {source}")
        destination = self.backup_dir / f"{_utc_stamp()}_{source.name}"
        shutil.copy2(source, destination)
        return {"source": str(source), "path": str(destination), "undo": {"op": "delete_created", "path": str(destination), "label": f"Delete backup {destination.name}"}}

    def backup_folder(self, folder_value: str | Path) -> dict[str, Any]:
        source = self.resolve_allowed(folder_value, must_exist=True)
        if not source.is_dir():
            raise FileManagerError(f"Path is not a folder: {source}")
        destination = self.backup_dir / f"{_utc_stamp()}_{source.name}.zip"
        return self.create_zip(source, destination)

    def overwrite_file(self, path_value: str | Path, content: str) -> dict[str, Any]:
        target = self.resolve_allowed(path_value, must_exist=True)
        if not target.is_file():
            raise FileManagerError(f"Path is not a file: {target}")
        self._block_secret_content(content)
        backup = self.backup_file(target)["path"]
        target.write_text(content, encoding="utf-8")
        return {"path": str(target), "backup_path": backup, "undo": {"op": "restore_backup", "backup_path": backup, "target_path": str(target), "label": f"Restore overwritten file {target.name}"}}

    def move_to_recycle_bin(self, path_value: str | Path) -> dict[str, Any]:
        source = self.resolve_allowed(path_value, must_exist=True)
        destination = self.recycle_dir / f"{_utc_stamp()}_{source.name}"
        counter = 1
        while destination.exists():
            destination = self.recycle_dir / f"{_utc_stamp()}_{counter}_{source.name}"
            counter += 1
        shutil.move(str(source), str(destination))
        return {"path": str(destination), "original_path": str(source), "recycle_provider": "jarvis_local_recycle", "undo": {"op": "move_path", "from": str(destination), "to": str(source), "label": f"Restore recycled path {source.name}"}}

    def permanent_delete(self, path_value: str | Path) -> dict[str, Any]:
        path = self.resolve_allowed(path_value, must_exist=True)
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
        return {"path": str(path), "permanent": True}

    def open_path(self, path_value: str | Path) -> dict[str, Any]:
        path = self.resolve_allowed(path_value, must_exist=True)
        if not hasattr(os, "startfile"):
            raise FileManagerError("Opening files is only supported on Windows with os.startfile.")
        os.startfile(str(path))  # type: ignore[attr-defined]
        return {"path": str(path), "method": "os.startfile"}

    def resolve_allowed(self, value: str | Path, must_exist: bool = False) -> Path:
        path = self._path_from_value(value)
        resolved = path.resolve(strict=False)
        self._block_system_path(resolved)
        check_path = resolved if resolved.exists() or not must_exist else resolved.parent
        if not any(_is_under(check_path, root) for root in self.allowed_roots()):
            raise FileManagerBlocked(f"Path is outside allowed folders: {resolved}")
        if must_exist and not resolved.exists():
            raise FileManagerError(f"Path does not exist: {resolved}")
        return resolved

    def health_check(self) -> HealthCheck:
        roots = self.list_allowed_folders()["allowed_folders"]
        existing = [root for root in roots if root["exists"] and root["is_dir"]]
        status = FeatureStatus.WORKING if existing else FeatureStatus.NOT_CONFIGURED
        return HealthCheck(
            name="file_manager",
            status=status,
            message=f"{len(existing)}/{len(roots)} allowed folder(s) are available.",
            details={"allowed_folders": roots, "recycle_dir": str(self.recycle_dir), "backup_dir": str(self.backup_dir)},
        )

    def _path_from_value(self, value: str | Path) -> Path:
        if isinstance(value, Path):
            raw = value
        else:
            text = value.strip()
            label = self._named_location(text)
            if label is not None:
                return label
            raw = Path(os.path.expandvars(text)).expanduser()
        if raw.is_absolute():
            return raw
        return self.config.root_dir / raw

    def _named_location(self, value: str) -> Path | None:
        normalized = value.strip().lower()
        roots = {root.name.lower(): root for root in self.allowed_roots()}
        labels = {
            "desktop": "desktop",
            "pulpit": "desktop",
            "downloads": "downloads",
            "pobrane": "downloads",
            "documents": "documents",
            "dokumenty": "documents",
            "jarvis": self.config.root_dir.name.lower(),
            "project": self.config.root_dir.name.lower(),
            "projekt": self.config.root_dir.name.lower(),
            "projekt jarvisa": self.config.root_dir.name.lower(),
            "jarvis project": self.config.root_dir.name.lower(),
        }
        mapped = labels.get(normalized)
        if mapped is None:
            return None
        if mapped in roots:
            return roots[mapped]
        if mapped == self.config.root_dir.name.lower():
            return self.config.root_dir
        return None

    def _walk_roots(self, roots: Iterable[Path]) -> Iterable[Path]:
        for root in roots:
            self._block_system_path(root)
            if root.is_file():
                yield root
                continue
            if not root.is_dir():
                continue
            for current, dirs, files in os.walk(root):
                current_path = Path(current)
                dirs[:] = [name for name in dirs if not self._is_blocked_part(name)]
                for name in dirs + files:
                    path = current_path / name
                    if not self._is_blocked_part(name):
                        yield path

    def _entry(self, path: Path) -> FileEntry:
        stat = path.stat()
        modified = datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat()
        return FileEntry(
            path=str(path),
            name=path.name,
            is_dir=path.is_dir(),
            size_bytes=0 if path.is_dir() else int(stat.st_size),
            modified_at=modified,
        )

    def _block_secret_content(self, content: str) -> None:
        finding = detect_sensitive_content(content)
        if finding.level == SensitivityLevel.SEVERE_SECRET:
            raise FileManagerBlocked("Refusing to write severe secret-looking content.")

    def _block_system_path(self, path: Path) -> None:
        lower = str(path).lower()
        for blocked in self.BLOCKED_PARTS:
            if blocked in lower:
                raise FileManagerBlocked(f"Path is blocked by file safety policy: {path}")

    def _is_blocked_part(self, name: str) -> bool:
        return name.lower() in self.BLOCKED_PARTS
