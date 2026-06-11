from __future__ import annotations

import argparse
import os
import subprocess
import time
from pathlib import Path
from typing import Any
import psutil

from jarvis.backend.config import project_root
from jarvis.backend.process_utils import run_process


def get_startup_folder() -> Path:
    app_data = os.environ.get("APPDATA")
    if not app_data:
        app_data = str(Path.home() / "AppData" / "Roaming")
    return Path(app_data) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"


def find_backend_process() -> psutil.Process | None:
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            cmd = proc.info.get('cmdline') or []
            cmd_str = " ".join(cmd).lower()
            if "python" in proc.info.get('name', '').lower() and (
                "jarvis.backend.run_server" in cmd_str or "jarvis.backend.server" in cmd_str
            ):
                return proc
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return None


def find_gui_process() -> psutil.Process | None:
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            cmd = proc.info.get('cmdline') or []
            cmd_str = " ".join(cmd).lower()
            if "python" in proc.info.get('name', '').lower() and "jarvis.app.main" in cmd_str:
                return proc
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return None


def autostart_status() -> bool:
    shortcut_path = get_startup_folder() / "ARIS.lnk"
    return shortcut_path.exists()


def runtime_status() -> dict[str, Any]:
    backend = find_backend_process()
    gui = find_gui_process()
    return {
        "backend_running": backend is not None,
        "backend_pid": backend.pid if backend else None,
        "gui_running": gui is not None,
        "gui_pid": gui.pid if gui else None,
        "autostart_enabled": autostart_status(),
        "log_path": str(project_root() / "logs" / "runtime"),
    }


def tray_status() -> dict[str, Any]:
    gui = find_gui_process()
    return {
        "status": "PARTIAL" if gui is not None else "NOT_CONFIGURED",
        "tray_available": None,
        "gui_running": gui is not None,
        "gui_pid": gui.pid if gui else None,
        "message": (
            "GUI process is running, but tray icon presence cannot be independently verified."
            if gui is not None
            else "GUI process is not running, so the A.R.I.S. tray icon is not available."
        ),
    }


def start_backend() -> dict[str, Any]:
    status = runtime_status()
    if status["backend_running"]:
        return {"status": "OK", "message": f"Backend już działa (PID: {status['backend_pid']})."}

    root = project_root()
    logs_dir = root / "logs" / "runtime"
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = logs_dir / "backend.log"

    try:
        with open(log_file, "a", encoding="utf-8") as lf:
            proc = subprocess.Popen(
                [str(root / ".venv" / "Scripts" / "python.exe"), "-m", "jarvis.backend.run_server", "--host", "127.0.0.1", "--port", "8765"],
                stdout=lf,
                stderr=lf,
                cwd=str(root),
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            )
        time.sleep(0.5)
        if proc.poll() is None:
            return {"status": "OK", "message": f"Backend został pomyślnie uruchomiony w tle (PID: {proc.pid})."}
        else:
            return {"status": "FAILED", "message": f"Uruchomienie backendu nie powiodło się (exit code: {proc.returncode}). Sprawdź logi w {log_file}."}
    except Exception as err:
        return {"status": "FAILED", "message": f"Wyjątek podczas uruchamiania backendu: {err}."}


def stop_backend() -> dict[str, Any]:
    backend = find_backend_process()
    if not backend:
        return {"status": "OK", "message": "Backend nie był uruchomiony."}

    try:
        backend.terminate()
        try:
            backend.wait(timeout=3.0)
            return {"status": "OK", "message": "Backend został zatrzymany."}
        except psutil.TimeoutExpired:
            backend.kill()
            return {"status": "OK", "message": "Backend został wymuszony do zatrzymania (SIGKILL)."}
    except Exception as err:
        return {"status": "FAILED", "message": f"Nie udało się zatrzymać backendu: {err}."}


def restart_backend() -> dict[str, Any]:
    stop_res = stop_backend()
    if stop_res["status"] == "FAILED":
        return stop_res
    return start_backend()


def enable_autostart_dry_run() -> list[str]:
    startup = get_startup_folder()
    root = project_root()
    return [
        f"Zlokalizowanie folderu startowego Windows: {startup}",
        f"Przygotowanie skrótu ARIS.lnk wskazującego na {root / 'run_gui.bat'}",
        "Zapisanie skrótu bez żądania uprawnień administratora"
    ]


def disable_autostart_dry_run() -> list[str]:
    startup = get_startup_folder()
    return [
        f"Zlokalizowanie skrótu ARIS.lnk w {startup}",
        "Usunięcie pliku skrótu z dysku"
    ]


def enable_autostart() -> dict[str, Any]:
    startup = get_startup_folder()
    root = project_root()
    shortcut_path = startup / "ARIS.lnk"
    target = root / "run_gui.bat"
    
    if not target.exists():
        return {"status": "FAILED", "message": f"Plik uruchomieniowy {target} nie istnieje."}

    try:
        ps_cmd = (
            f'$WshShell = New-Object -ComObject WScript.Shell; '
            f'$Shortcut = $WshShell.CreateShortcut("{shortcut_path}"); '
            f'$Shortcut.TargetPath = "{target}"; '
            f'$Shortcut.WorkingDirectory = "{root}"; '
            f'$Shortcut.Save()'
        )
        res = run_process(["powershell", "-Command", ps_cmd])
        if res.returncode != 0:
            return {"status": "FAILED", "message": f"Błąd PowerShell podczas zapisu skrótu: {res.stderr.strip()}"}
        return {"status": "OK", "message": f"Autostart został pomyślnie włączony. Utworzono skrót w: {shortcut_path}."}
    except Exception as err:
        return {"status": "FAILED", "message": f"Wyjątek podczas włączania autostartu: {err}."}


def disable_autostart() -> dict[str, Any]:
    shortcut_path = get_startup_folder() / "ARIS.lnk"
    if not shortcut_path.exists():
        return {"status": "OK", "message": "Autostart nie jest włączony (brak skrótu)."}

    try:
        shortcut_path.unlink()
        return {"status": "OK", "message": "Autostart został pomyślnie wyłączony (skrót usunięty)."}
    except Exception as err:
        return {"status": "FAILED", "message": f"Błąd usuwania skrótu autostartu: {err}."}


def open_logs_folder() -> dict[str, Any]:
    logs_dir = project_root() / "logs" / "runtime"
    logs_dir.mkdir(parents=True, exist_ok=True)
    try:
        if os.name != "nt":
            return {
                "status": "NOT_CONFIGURED",
                "message": f"Opening the logs folder is supported on Windows only. Log path: {logs_dir}.",
                "log_path": str(logs_dir),
            }
        os.startfile(str(logs_dir))
        return {"status": "OK", "message": f"Otwarto folder logów: {logs_dir}.", "log_path": str(logs_dir)}
    except Exception as err:
        return {"status": "FAILED", "message": f"Nie udało się otworzyć folderu logów: {err}.", "log_path": str(logs_dir)}


def package_status() -> dict[str, Any]:
    return {
        "status": "PARTIAL",
        "message": "Instalator MSI oraz pełne paczkowanie EXE nie są jeszcze zaimplementowane.",
        "details": {
            "exe_ready": False,
            "msi_ready": False,
            "next_step": "Wdrożenie PyInstallera oraz WiX Toolset w kolejnej fazie projektu."
        }
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="A.R.I.S. Windows Runtime Manager")
    parser.add_argument("action", choices=["status", "start", "stop", "restart", "autostart-status", "enable-autostart", "disable-autostart", "package-status", "open-logs", "tray-status", "open-gui", "open-tray", "diagnostics"])
    args = parser.parse_args()

    if args.action == "status":
        print(f"Status: {runtime_status()}")
    elif args.action == "start":
        print(start_backend())
    elif args.action == "stop":
        print(stop_backend())
    elif args.action == "restart":
        print(restart_backend())
    elif args.action == "autostart-status":
        print(f"Autostart enabled: {autostart_status()}")
    elif args.action == "enable-autostart":
        print(enable_autostart())
    elif args.action == "disable-autostart":
        print(disable_autostart())
    elif args.action == "package-status":
        print(package_status())
    elif args.action == "open-logs":
        print(open_logs_folder())
    elif args.action == "tray-status":
        print(tray_status())
    elif args.action == "open-gui":
        print({
            "status": "PARTIAL",
            "message": "This CLI can report GUI state but cannot safely focus an existing GUI window.",
            **runtime_status(),
        })
    elif args.action == "open-tray":
        print(tray_status())
    elif args.action == "diagnostics":
        print(runtime_status())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
