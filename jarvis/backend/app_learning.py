from __future__ import annotations

import ctypes
import os
from pathlib import Path
from typing import Any, Callable

import psutil

from jarvis.backend.app_discovery import AppEntry, AppRegistry, LaunchMethod, app_id_for


class AppLearning:
    def __init__(self, registry: AppRegistry, active_window_provider: Callable[[], dict[str, Any]] | None = None) -> None:
        self.registry = registry
        self.active_window_provider = active_window_provider or self._active_window_process

    def teach_path(self, path: str, name: str = "", aliases: list[str] | None = None, user_approved: bool = False) -> AppEntry:
        expanded = Path(os.path.expandvars(path)).expanduser()
        if not expanded.exists() or not expanded.is_file():
            raise ValueError(f"Application path does not exist: {expanded}")
        display = name.strip() or expanded.stem
        suffix = expanded.suffix.casefold()
        if suffix in {".bat", ".cmd", ".ps1", ".msi"} and not user_approved:
            raise ValueError("Scripts and installers require explicit user approval before learning.")
        entry = AppEntry(
            app_id=app_id_for(display),
            display_name=display,
            aliases=aliases or [display],
            launch_methods=[LaunchMethod(type="path", path=str(expanded), confidence=1.0 if user_approved else 0.75)],
            process_names=[expanded.name] if suffix == ".exe" else [],
            window_title_patterns=[display],
            user_approved=user_approved,
            source="taught",
            status="UNKNOWN",
        )
        return self.registry.upsert(entry)

    def teach_shortcut(self, path: str, name: str = "", aliases: list[str] | None = None, user_approved: bool = True) -> AppEntry:
        shortcut = Path(os.path.expandvars(path)).expanduser()
        if not shortcut.exists() or shortcut.suffix.casefold() not in {".lnk", ".appref-ms", ".url"}:
            raise ValueError(f"Shortcut path is invalid: {shortcut}")
        display = name.strip() or shortcut.stem
        return self.registry.upsert(
            AppEntry(
                app_id=app_id_for(display),
                display_name=display,
                aliases=aliases or [display],
                launch_methods=[LaunchMethod(type="start_menu", path=str(shortcut), confidence=0.95)],
                window_title_patterns=[display],
                user_approved=user_approved,
                source="taught",
                status="UNKNOWN",
            )
        )

    def teach_active(self, name: str = "", aliases: list[str] | None = None, user_approved: bool = False) -> dict[str, Any]:
        active = self.active_window_provider()
        process_name = str(active.get("process_name", "")).strip()
        path = str(active.get("exe", "") or "").strip()
        title = str(active.get("title", "")).strip()
        if not process_name:
            return {"status": "NOT_FOUND", "message": "Nie wykryłem procesu aktywnego okna.", "active_window": active}
        display = name.strip() or Path(process_name).stem
        methods = [LaunchMethod(type="path", path=path, confidence=0.9 if user_approved else 0.65)] if path else []
        entry = self.registry.upsert(
            AppEntry(
                app_id=app_id_for(display),
                display_name=display,
                aliases=aliases or [display],
                launch_methods=methods,
                process_names=[process_name],
                window_title_patterns=[title] if title else [display],
                user_approved=user_approved,
                source="taught",
                status="PARTIAL",
            )
        )
        return {"status": "LEARNED", "message": f"Wykryłem proces {process_name}. Zapisałem jako {display}.", "app": entry.to_dict(), "active_window": active}

    def add_alias(self, app_id: str, alias: str) -> AppEntry:
        if app_id not in self.registry.entries:
            raise KeyError(f"Application not found: {app_id}")
        return self.registry.set_alias(app_id, alias)

    def _active_window_process(self) -> dict[str, Any]:
        if os.name != "nt":
            return {}
        try:
            user32 = ctypes.windll.user32  # type: ignore[attr-defined]
            hwnd = user32.GetForegroundWindow()
            if not hwnd:
                return {}
            length = user32.GetWindowTextLengthW(hwnd)
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buffer, length + 1)
            pid = ctypes.c_ulong()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            process = psutil.Process(pid.value)
            return {"hwnd": int(hwnd), "title": buffer.value, "pid": pid.value, "process_name": process.name(), "exe": process.exe()}
        except (OSError, psutil.Error):
            return {}
