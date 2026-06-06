from __future__ import annotations

import json
import os
import re
import subprocess
import threading
import time
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import psutil

from jarvis.backend.logger import JsonlLogger
from jarvis.backend.status import FeatureStatus, HealthCheck


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_app_name(value: str) -> str:
    clean = value.casefold().strip().replace("ł", "l")
    clean = re.sub(r"\.(exe|lnk|appref-ms)$", "", clean)
    clean = re.sub(r"[^a-z0-9ąćęłńóśźż]+", " ", clean)
    return " ".join(clean.split())


def app_id_for(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", normalize_app_name(value)).strip("_")
    return slug[:80] or "unknown_app"


@dataclass(frozen=True)
class LaunchMethod:
    type: str
    path: str = ""
    value: str = ""
    args: list[str] = field(default_factory=list)
    confidence: float = 0.5

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LaunchMethod":
        return cls(
            type=str(data.get("type", "")),
            path=str(data.get("path", "")),
            value=str(data.get("value", "")),
            args=[str(item) for item in data.get("args", [])],
            confidence=float(data.get("confidence", 0.5)),
        )

    def to_dict(self) -> dict[str, Any]:
        return {"type": self.type, "path": self.path, "value": self.value, "args": self.args, "confidence": self.confidence}

    @property
    def key(self) -> str:
        return f"{self.type}:{self.path or self.value}:{self.args}"


@dataclass(frozen=True)
class AppEntry:
    app_id: str
    display_name: str
    aliases: list[str] = field(default_factory=list)
    category: str = "application"
    launch_methods: list[LaunchMethod] = field(default_factory=list)
    process_names: list[str] = field(default_factory=list)
    window_title_patterns: list[str] = field(default_factory=list)
    last_successful_launch_method: dict[str, Any] | None = None
    last_verified_at: str | None = None
    launch_success_count: int = 0
    launch_fail_count: int = 0
    user_approved: bool = False
    source: str = "discovered"
    status: str = "UNKNOWN"
    last_seen: str = field(default_factory=_now)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AppEntry":
        return cls(
            app_id=str(data["app_id"]),
            display_name=str(data.get("display_name", data["app_id"])),
            aliases=[str(item) for item in data.get("aliases", [])],
            category=str(data.get("category", "application")),
            launch_methods=[LaunchMethod.from_dict(item) for item in data.get("launch_methods", []) if isinstance(item, dict)],
            process_names=[str(item) for item in data.get("process_names", [])],
            window_title_patterns=[str(item) for item in data.get("window_title_patterns", [])],
            last_successful_launch_method=data.get("last_successful_launch_method"),
            last_verified_at=data.get("last_verified_at"),
            launch_success_count=int(data.get("launch_success_count", 0)),
            launch_fail_count=int(data.get("launch_fail_count", 0)),
            user_approved=bool(data.get("user_approved", False)),
            source=str(data.get("source", "discovered")),
            status=str(data.get("status", "UNKNOWN")),
            last_seen=str(data.get("last_seen", _now())),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "app_id": self.app_id,
            "display_name": self.display_name,
            "aliases": self.aliases,
            "category": self.category,
            "launch_methods": [method.to_dict() for method in self.launch_methods],
            "process_names": self.process_names,
            "window_title_patterns": self.window_title_patterns,
            "last_successful_launch_method": self.last_successful_launch_method,
            "last_verified_at": self.last_verified_at,
            "launch_success_count": self.launch_success_count,
            "launch_fail_count": self.launch_fail_count,
            "user_approved": self.user_approved,
            "source": self.source,
            "status": self.status,
            "last_seen": self.last_seen,
        }


COMMON_HINTS: dict[str, dict[str, Any]] = {
    "discord": {"aliases": ["discord", "disc", "dc", "discorda"], "process_names": ["Discord.exe"], "uris": ["discord:"]},
    "spotify": {"aliases": ["spotify", "spotek", "spotka"], "process_names": ["Spotify.exe"], "uris": ["spotify:"]},
    "steam": {"aliases": ["steam"], "process_names": ["steam.exe"], "uris": ["steam:"]},
    "epic games launcher": {"aliases": ["epic", "epic games"], "process_names": ["EpicGamesLauncher.exe"]},
    "rockstar games launcher": {"aliases": ["rockstar", "rockstar launcher"], "process_names": ["Launcher.exe"]},
    "obs": {"aliases": ["obs", "obs studio"], "process_names": ["obs64.exe", "obs32.exe"]},
    "visual studio code": {"aliases": ["vscode", "vs code", "code"], "process_names": ["Code.exe"], "uris": ["vscode:"]},
    "google chrome": {"aliases": ["chrome", "google chrome"], "process_names": ["chrome.exe"]},
    "microsoft edge": {"aliases": ["edge", "microsoft edge"], "process_names": ["msedge.exe"]},
    "firefox": {"aliases": ["firefox"], "process_names": ["firefox.exe"]},
    "telegram": {"aliases": ["telegram"], "process_names": ["Telegram.exe"], "uris": ["tg:"]},
    "whatsapp": {"aliases": ["whatsapp"], "process_names": ["WhatsApp.exe"], "uris": ["whatsapp:"]},
    "capcut": {"aliases": ["capcut"], "process_names": ["CapCut.exe"]},
    "blender": {"aliases": ["blender"], "process_names": ["blender.exe"]},
    "notepad": {"aliases": ["notepad", "notatnik"], "process_names": ["notepad.exe"]},
    "calculator": {"aliases": ["calculator", "kalkulator"], "process_names": ["CalculatorApp.exe"], "uris": ["calculator:"]},
    "windows settings": {"aliases": ["settings", "ustawienia"], "process_names": ["SystemSettings.exe"], "uris": ["ms-settings:"]},
    "file explorer": {"aliases": ["explorer", "file explorer", "eksplorator"], "process_names": ["explorer.exe"]},
}


class AppRegistry:
    def __init__(self, path: Path, aliases_path: Path, logger: JsonlLogger | None = None) -> None:
        self.path = path
        self.aliases_path = aliases_path
        self.logger = logger
        self._lock = threading.RLock()
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_text("{}", encoding="utf-8")
        if not aliases_path.exists():
            aliases_path.write_text("{}", encoding="utf-8")
        self.entries: dict[str, AppEntry] = {}
        self.aliases: dict[str, str] = {}
        self.load()

    def load(self) -> None:
        raw = json.loads(self.path.read_text(encoding="utf-8") or "{}")
        aliases = json.loads(self.aliases_path.read_text(encoding="utf-8") or "{}")
        self.entries = {key: AppEntry.from_dict(value) for key, value in raw.items() if isinstance(value, dict)}
        self.aliases = {normalize_app_name(str(key)): str(value) for key, value in aliases.items()}

    def save(self) -> None:
        with self._lock:
            self._atomic_write(self.path, {key: value.to_dict() for key, value in sorted(self.entries.items())})
            self._atomic_write(self.aliases_path, dict(sorted(self.aliases.items())))

    def upsert(self, entry: AppEntry, save: bool = True) -> AppEntry:
        with self._lock:
            existing = self.entries.get(entry.app_id)
            if existing:
                methods = {method.key: method for method in existing.launch_methods}
                methods.update({method.key: method for method in entry.launch_methods})
                entry = replace(
                    existing,
                    display_name=entry.display_name or existing.display_name,
                    aliases=sorted(set(existing.aliases + entry.aliases)),
                    launch_methods=sorted(methods.values(), key=lambda item: item.confidence, reverse=True),
                    process_names=sorted(set(existing.process_names + entry.process_names)),
                    window_title_patterns=sorted(set(existing.window_title_patterns + entry.window_title_patterns)),
                    user_approved=existing.user_approved or entry.user_approved,
                    source="taught" if entry.source == "taught" else existing.source,
                    last_seen=_now(),
                )
            self.entries[entry.app_id] = entry
            for alias in [entry.display_name, entry.app_id, *entry.aliases]:
                self.aliases[normalize_app_name(alias)] = entry.app_id
            if save:
                self.save()
            return entry

    def find(self, name: str) -> list[AppEntry]:
        normalized = normalize_app_name(name)
        exact = [
            entry for entry in self.entries.values()
            if normalized in {normalize_app_name(entry.display_name), normalize_app_name(entry.app_id), *(normalize_app_name(alias) for alias in entry.aliases)}
        ]
        if exact:
            return exact
        exact_id = self.aliases.get(normalized)
        if exact_id and exact_id in self.entries:
            return [self.entries[exact_id]]
        return [
            entry for entry in self.entries.values()
            if normalized and (
                normalized in normalize_app_name(entry.display_name)
                or any(normalized in normalize_app_name(alias) for alias in entry.aliases)
            )
        ]

    def set_alias(self, app_id: str, alias: str) -> AppEntry:
        entry = self.entries[app_id]
        updated = replace(entry, aliases=sorted(set([*entry.aliases, alias])), user_approved=True)
        return self.upsert(updated)

    def remove(self, app_id: str) -> bool:
        removed = self.entries.pop(app_id, None)
        if removed is None:
            return False
        self.aliases = {key: value for key, value in self.aliases.items() if value != app_id}
        self.save()
        return True

    def record_launch(self, app_id: str, method: LaunchMethod | None, verified: bool, failed: bool = False) -> None:
        entry = self.entries.get(app_id)
        if entry is None:
            return
        updated = replace(
            entry,
            last_successful_launch_method=method.to_dict() if verified and method else entry.last_successful_launch_method,
            last_verified_at=_now() if verified else entry.last_verified_at,
            launch_success_count=entry.launch_success_count + (1 if verified else 0),
            launch_fail_count=entry.launch_fail_count + (1 if failed else 0),
            status="WORKING" if verified else "BROKEN" if failed else "PARTIAL",
        )
        self.entries[app_id] = updated
        self.save()

    def _atomic_write(self, path: Path, data: dict[str, Any]) -> None:
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        temporary.replace(path)


class AppDiscovery:
    def __init__(
        self,
        registry: AppRegistry,
        logger: JsonlLogger | None = None,
        source_roots: dict[str, list[Path]] | None = None,
        registry_provider: Callable[[], list[dict[str, Any]]] | None = None,
        uri_provider: Callable[[], list[str]] | None = None,
        launcher: Callable[[LaunchMethod], None] | None = None,
        process_provider: Callable[[], list[dict[str, Any]]] | None = None,
    ) -> None:
        self.registry = registry
        self.logger = logger
        self.source_roots = source_roots or self._default_roots()
        self.registry_provider = registry_provider or self._registry_app_paths
        self.uri_provider = uri_provider or self._registry_uri_schemes
        self.launcher = launcher or self._launch_method
        self.process_provider = process_provider or self._running_processes
        self._scan_lock = threading.Lock()
        self._background_thread: threading.Thread | None = None
        self._background_stop = threading.Event()
        self._background_state = "COLD"

    def scan(self, include_known_locations: bool = True) -> dict[str, Any]:
        with self._scan_lock:
            return self._scan_once(include_known_locations)

    def _scan_once(self, include_known_locations: bool) -> dict[str, Any]:
        before = len(self.registry.entries)
        discovered: list[AppEntry] = []
        for source in ["start_menu", "desktop"]:
            for root in self.source_roots.get(source, []):
                discovered.extend(self._scan_shortcuts(root, source))
        for item in self.registry_provider():
            path = str(item.get("path", ""))
            name = str(item.get("name") or Path(path).stem)
            discovered.append(self._entry_from_path(name, path, "registry_app_path", 0.95))
        for scheme in self.uri_provider():
            hint = self._hint_for_uri(scheme)
            if hint:
                discovered.append(self._entry_from_hint(hint, scheme))
            else:
                name = scheme.rstrip(":")
                discovered.append(
                    AppEntry(
                        app_id=app_id_for(name),
                        display_name=name.replace("-", " ").title(),
                        aliases=[name],
                        launch_methods=[LaunchMethod(type="uri", value=scheme, confidence=0.5)],
                        source="discovered",
                        status="UNKNOWN",
                    )
                )
        if include_known_locations:
            for root in self.source_roots.get("known_locations", []):
                discovered.extend(self._scan_executables(root))
        discovered.extend(self._entries_from_running())
        for entry in discovered:
            self.registry.upsert(entry, save=False)
        self.registry.save()
        return {"before": before, "after": len(self.registry.entries), "discovered": len(discovered), "apps": [entry.to_dict() for entry in self.list_apps()]}

    def start_background(self, interval_seconds: float = 1800.0) -> dict[str, Any]:
        if self._background_thread is not None and self._background_thread.is_alive():
            return self.background_status()
        self._background_stop.clear()
        self._background_thread = threading.Thread(
            target=self._background_loop,
            args=(max(60.0, interval_seconds),),
            name="jarvis-app-discovery",
            daemon=True,
        )
        self._background_thread.start()
        return self.background_status()

    def background_status(self) -> dict[str, Any]:
        return {
            "state": self._background_state,
            "running": bool(self._background_thread and self._background_thread.is_alive()),
            "full_disk_scanned": False,
        }

    def list_apps(self) -> list[AppEntry]:
        return sorted(self.registry.entries.values(), key=lambda item: item.display_name.casefold())

    def resolve(self, name: str, rescan: bool = True) -> list[AppEntry]:
        matches = self.registry.find(name)
        if not matches and rescan:
            self.scan(include_known_locations=False)
            matches = self.registry.find(name)
        return matches

    def launch(self, name: str, verify_timeout: float = 1.5) -> dict[str, Any]:
        matches = self.resolve(name)
        if not matches:
            return {"status": "NOT_FOUND", "verified": False, "message": f"Nie znalazłem aplikacji {name} w rejestrze, menu Start ani na pulpicie. Mogę ją dodać, jeśli wskażesz plik, skrót albo otworzysz ją ręcznie i powiesz: 'Jarvis, naucz się tej aplikacji'.", "candidates": []}
        if len(matches) > 1:
            names = [entry.display_name for entry in matches[:5]]
            return {"status": "AMBIGUOUS", "verified": False, "message": f"Znalazłem kilka aplikacji pasujących do {name}: {', '.join(names)}. Którą wybrać?", "candidates": [entry.to_dict() for entry in matches[:5]]}
        entry = matches[0]
        methods = self._ordered_methods(entry)
        before = self._matching_processes(entry, methods[0] if methods else None)
        if before:
            self.registry.record_launch(entry.app_id, None, verified=True)
            return {"status": "VERIFIED", "verified": True, "message": f"{entry.display_name} już działa.", "app": entry.to_dict(), "verification": {"method": "process_already_running", "processes": before}}
        if not methods:
            self.registry.record_launch(entry.app_id, None, verified=False, failed=True)
            return {"status": "NOT_FOUND", "verified": False, "message": f"Nie znalazłem działającej metody uruchomienia dla {entry.display_name}. Możesz wskazać plik lub skrót.", "app": entry.to_dict()}
        if any(
            Path(method.path).suffix.casefold() in {".bat", ".cmd", ".ps1", ".msi"}
            or any(marker in entry.display_name.casefold() for marker in {"setup", "installer", "uninstall"})
            for method in methods
        ):
            return {
                "status": "BLOCKED",
                "verified": False,
                "message": f"Nie uruchomiłem {entry.display_name}: skrypty i instalatory nie są uruchamiane przez zwykły launcher aplikacji.",
                "app": entry.to_dict(),
            }
        if entry.source == "taught" and not entry.user_approved and any(method.type == "path" for method in methods):
            return {
                "status": "BLOCKED",
                "verified": False,
                "message": f"Ścieżka aplikacji {entry.display_name} została wykryta, ale nie jest jeszcze zatwierdzona przez użytkownika.",
                "app": entry.to_dict(),
            }
        errors: list[str] = []
        for method in methods:
            try:
                self.launcher(method)
            except Exception as exc:
                errors.append(f"{method.type}: {exc}")
                continue
            deadline = time.monotonic() + max(0.0, verify_timeout)
            processes: list[dict[str, Any]] = []
            while time.monotonic() <= deadline:
                processes = self._matching_processes(entry, method)
                if processes:
                    break
                time.sleep(0.05)
            if processes:
                self.registry.record_launch(entry.app_id, method, verified=True)
                return {"status": "VERIFIED", "verified": True, "message": f"Otworzyłem {entry.display_name}.", "app": entry.to_dict(), "launch_method": method.to_dict(), "verification": {"method": "process", "processes": processes}}
            self.registry.record_launch(entry.app_id, method, verified=False)
            return {"status": "LAUNCHED_UNVERIFIED", "verified": False, "message": f"Wysłałem polecenie otwarcia {entry.display_name}, ale nie mogę potwierdzić wyniku.", "app": entry.to_dict(), "launch_method": method.to_dict(), "verification": {"method": "none"}}
        self.registry.record_launch(entry.app_id, methods[0] if methods else None, verified=False, failed=True)
        return {"status": "FAILED", "verified": False, "message": f"Nie udało się uruchomić {entry.display_name}. Powód: {'; '.join(errors)}", "app": entry.to_dict(), "errors": errors}

    def health_check(self) -> HealthCheck:
        apps = self.list_apps()
        return HealthCheck(
            name="app_discovery",
            status=FeatureStatus.WORKING,
            message=f"{len(apps)} application registry entries loaded.",
            details={
                "count": len(apps),
                "learned": sum(1 for app in apps if app.source == "taught"),
                "broken": sum(1 for app in apps if app.status == "BROKEN"),
                "needs_verification": sum(1 for app in apps if app.status in {"UNKNOWN", "PARTIAL"}),
                "background": self.background_status(),
            },
        )

    def _ordered_methods(self, entry: AppEntry) -> list[LaunchMethod]:
        methods = list(entry.launch_methods)
        if entry.last_successful_launch_method:
            preferred = LaunchMethod.from_dict(entry.last_successful_launch_method)
            methods = [preferred, *[method for method in methods if method.key != preferred.key]]
        return sorted(methods, key=lambda item: item.confidence, reverse=True)

    def _scan_shortcuts(self, root: Path, source: str) -> list[AppEntry]:
        if not root.exists():
            return []
        result: list[AppEntry] = []
        for path in root.rglob("*"):
            if path.is_file() and path.suffix.casefold() in {".lnk", ".appref-ms", ".url"}:
                result.append(
                    AppEntry(
                        app_id=app_id_for(path.stem),
                        display_name=path.stem,
                        aliases=[path.stem],
                        launch_methods=[LaunchMethod(type=source, path=str(path), confidence=0.9)],
                        source="discovered",
                        status="UNKNOWN",
                    )
                )
        return result

    def _scan_executables(self, root: Path, max_depth: int = 3, limit: int = 500) -> list[AppEntry]:
        if not root.exists():
            return []
        result: list[AppEntry] = []
        base_depth = len(root.parts)
        for current, dirs, files in os.walk(root):
            depth = len(Path(current).parts) - base_depth
            if depth >= max_depth:
                dirs[:] = []
            for filename in files:
                if len(result) >= limit:
                    return result
                if filename.casefold().endswith(".exe") and not any(marker in filename.casefold() for marker in ["unins", "update", "setup", "installer", "crash"]):
                    result.append(self._entry_from_path(Path(filename).stem, str(Path(current) / filename), "path", 0.55))
        return result

    def _entry_from_path(self, name: str, path: str, method_type: str, confidence: float) -> AppEntry:
        expanded = str(Path(os.path.expandvars(path)).expanduser())
        return AppEntry(
            app_id=app_id_for(name),
            display_name=name,
            aliases=[name],
            launch_methods=[LaunchMethod(type=method_type, path=expanded, confidence=confidence)],
            process_names=[Path(expanded).name] if expanded else [],
            window_title_patterns=[name],
            source="discovered",
            status="UNKNOWN",
        )

    def _entry_from_hint(self, name: str, scheme: str) -> AppEntry:
        hint = COMMON_HINTS[name]
        return AppEntry(
            app_id=app_id_for(name),
            display_name=name.title(),
            aliases=list(hint.get("aliases", [])),
            launch_methods=[LaunchMethod(type="uri", value=scheme, confidence=0.7)],
            process_names=list(hint.get("process_names", [])),
            window_title_patterns=[name],
            source="built_in",
            status="UNKNOWN",
        )

    def _entries_from_running(self) -> list[AppEntry]:
        result: list[AppEntry] = []
        for process in self.process_provider():
            name = str(process.get("name", "")).strip()
            path = str(process.get("exe", "") or "").strip()
            if not name:
                continue
            result.append(
                AppEntry(
                    app_id=app_id_for(Path(name).stem),
                    display_name=Path(name).stem,
                    aliases=[Path(name).stem],
                    launch_methods=[LaunchMethod(type="path", path=path, confidence=0.65)] if path else [],
                    process_names=[name],
                    source="discovered",
                    status="PARTIAL",
                )
            )
        return result

    def _matching_processes(self, entry: AppEntry, method: LaunchMethod | None = None) -> list[dict[str, Any]]:
        names = {name.casefold() for name in entry.process_names}
        expected_path = str(Path(method.path).resolve()).casefold() if method and method.path and Path(method.path).exists() else ""
        matches = []
        for process in self.process_provider():
            name = str(process.get("name", "")).casefold()
            exe = str(process.get("exe", "") or "")
            path_matches = bool(expected_path and exe and str(Path(exe).resolve()).casefold() == expected_path)
            if path_matches or (not expected_path and name in names):
                matches.append(process)
        return matches

    def _running_processes(self) -> list[dict[str, Any]]:
        result = []
        for process in psutil.process_iter(["pid", "name", "exe"]):
            try:
                result.append({"pid": process.info.get("pid"), "name": process.info.get("name"), "exe": process.info.get("exe")})
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        return result

    def _launch_method(self, method: LaunchMethod) -> None:
        if method.type == "uri":
            if not hasattr(os, "startfile"):
                raise RuntimeError("URI launching requires Windows.")
            os.startfile(method.value)  # type: ignore[attr-defined]
            return
        path = Path(os.path.expandvars(method.path)).expanduser()
        if not path.exists():
            raise FileNotFoundError(f"Launch target does not exist: {path}")
        if method.type in {"start_menu", "desktop"} and hasattr(os, "startfile"):
            os.startfile(str(path))  # type: ignore[attr-defined]
            return
        subprocess.Popen([str(path), *method.args], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)

    def _hint_for_uri(self, scheme: str) -> str | None:
        clean = scheme.casefold().rstrip(":")
        for name, hint in COMMON_HINTS.items():
            if any(str(uri).casefold().rstrip(":") == clean for uri in hint.get("uris", [])):
                return name
        return None

    def _default_roots(self) -> dict[str, list[Path]]:
        env = os.environ
        return {
            "start_menu": [
                Path(env.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
                Path(env.get("PROGRAMDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
            ],
            "desktop": [Path.home() / "Desktop", Path(env.get("PUBLIC", "")) / "Desktop"],
            "known_locations": [
                Path(env.get("ProgramFiles", "")),
                Path(env.get("ProgramFiles(x86)", "")),
                Path(env.get("LOCALAPPDATA", "")) / "Programs",
                Path(env.get("LOCALAPPDATA", "")) / "Microsoft/WindowsApps",
            ],
        }

    def _background_loop(self, interval_seconds: float) -> None:
        while not self._background_stop.is_set():
            self._background_state = "SCANNING"
            try:
                self.scan(include_known_locations=True)
                self._background_state = "READY"
            except Exception as exc:
                self._background_state = f"ERROR: {exc}"
            self._background_stop.wait(interval_seconds)

    def _registry_app_paths(self) -> list[dict[str, Any]]:
        if os.name != "nt":
            return []
        try:
            import winreg
        except ImportError:
            return []
        result = []
        roots = [winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE]
        keys = [r"Software\Microsoft\Windows\CurrentVersion\App Paths", r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\App Paths"]
        for root in roots:
            for key_name in keys:
                try:
                    with winreg.OpenKey(root, key_name) as key:
                        for index in range(winreg.QueryInfoKey(key)[0]):
                            child = winreg.EnumKey(key, index)
                            with winreg.OpenKey(key, child) as subkey:
                                path, _ = winreg.QueryValueEx(subkey, "")
                                result.append({"name": Path(child).stem, "path": str(path)})
                except OSError:
                    continue
        return result

    def _registry_uri_schemes(self) -> list[str]:
        if os.name != "nt":
            return []
        try:
            import winreg
        except ImportError:
            return []
        result = []
        try:
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "") as root:
                for index in range(min(winreg.QueryInfoKey(root)[0], 5000)):
                    name = winreg.EnumKey(root, index)
                    try:
                        with winreg.OpenKey(root, name) as key:
                            winreg.QueryValueEx(key, "URL Protocol")
                            result.append(f"{name}:")
                    except OSError:
                        continue
        except OSError:
            pass
        return result
