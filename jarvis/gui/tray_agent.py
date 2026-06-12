from __future__ import annotations

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QStyle, QSystemTrayIcon, QWidget, QMessageBox

from jarvis.backend.orchestrator import JarvisRuntime
from jarvis.backend import windows_runtime
from jarvis.gui.action_confirmation import request_action_confirmation
import os


class TrayAgent:
    def __init__(self, runtime: JarvisRuntime, window: QWidget, open_palette_callback) -> None:
        self.runtime = runtime
        self.window = window
        self.open_palette_callback = open_palette_callback
        self.available = QSystemTrayIcon.isSystemTrayAvailable()
        self.tray: QSystemTrayIcon | None = None
        if not self.available:
            return

        icon = QApplication.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)
        self.tray = QSystemTrayIcon(icon, window)
        self.tray.setToolTip("A.R.I.S. — Adaptive Reasoning & Integrated System")

        menu = QMenu(window)
        menu.aboutToShow.connect(self.update_menu)
        self.tray.setContextMenu(menu)
        self.tray.show()

    def update_menu(self) -> None:
        if not self.tray:
            return
        menu = self.tray.contextMenu()
        if not menu:
            return
        menu.clear()

        status = windows_runtime.runtime_status()
        b_pid = status.get("backend_pid")
        gui_pid = os.getpid()

        # A.R.I.S. status
        online_str = "Online" if status.get("backend_running") else "Offline"
        status_action = QAction(f"A.R.I.S. Status: {online_str}", menu)
        status_action.setEnabled(False)
        menu.addAction(status_action)

        # Backend status
        backend_str = f"Backend: Running (PID: {b_pid})" if status.get("backend_running") else "Backend: Stopped"
        backend_action = QAction(backend_str, menu)
        backend_action.setEnabled(False)
        menu.addAction(backend_action)

        # GUI status
        gui_action = QAction(f"GUI: Running (PID: {gui_pid})", menu)
        gui_action.setEnabled(False)
        menu.addAction(gui_action)

        # Autostart status
        autostart_str = "Enabled" if status.get("autostart_enabled") else "Disabled"
        autostart_action = QAction(f"Autostart: {autostart_str}", menu)
        autostart_action.setEnabled(False)
        menu.addAction(autostart_action)

        menu.addSeparator()

        # Open A.R.I.S.
        show_action = QAction("Open A.R.I.S.", menu)
        show_action.triggered.connect(self.show_window)
        menu.addAction(show_action)

        palette_action = QAction("Command Palette", menu)
        palette_action.triggered.connect(self.open_palette_callback)
        menu.addAction(palette_action)

        # Start/Stop/Restart Backend
        start_act = QAction("Start Backend", menu)
        start_act.setEnabled(not status.get("backend_running"))
        start_act.triggered.connect(self.start_backend)
        menu.addAction(start_act)

        stop_act = QAction("Stop Backend", menu)
        stop_act.setEnabled(bool(status.get("backend_running")))
        stop_act.triggered.connect(self.stop_backend)
        menu.addAction(stop_act)

        restart_act = QAction("Restart Backend", menu)
        restart_act.setEnabled(bool(status.get("backend_running")))
        restart_act.triggered.connect(self.restart_backend)
        menu.addAction(restart_act)

        # Open logs folder
        logs_act = QAction("Open Logs Folder", menu)
        logs_act.triggered.connect(self.open_logs)
        menu.addAction(logs_act)

        # Run diagnostics / show status
        diag_act = QAction("Diagnostics / Show Status", menu)
        diag_act.triggered.connect(self.show_status)
        menu.addAction(diag_act)

        menu.addSeparator()

        # Enable/Disable Autostart
        enable_act = QAction("Enable Autostart", menu)
        enable_act.setEnabled(not status.get("autostart_enabled"))
        enable_act.triggered.connect(self.enable_autostart)
        menu.addAction(enable_act)

        disable_act = QAction("Disable Autostart", menu)
        disable_act.setEnabled(bool(status.get("autostart_enabled")))
        disable_act.triggered.connect(self.disable_autostart)
        menu.addAction(disable_act)

        # Emergency Stop
        stop_action = QAction("Emergency Stop", menu)
        stop_action.triggered.connect(self.emergency_stop)
        menu.addAction(stop_action)

        menu.addSeparator()

        # Quit
        quit_action = QAction("Exit Tray", menu)
        quit_action.triggered.connect(QApplication.instance().quit)
        menu.addAction(quit_action)

    def show_window(self) -> None:
        self.window.showNormal()
        self.window.activateWindow()
        self.window.raise_()

    def start_backend(self) -> None:
        self._execute_runtime_capability("runtime.start")

    def stop_backend(self) -> None:
        self._execute_runtime_capability("runtime.stop")

    def restart_backend(self) -> None:
        self._execute_runtime_capability("runtime.restart")

    def open_logs(self) -> None:
        self._execute_runtime_capability("runtime.open_logs")

    def show_status(self) -> None:
        self._execute_runtime_capability("runtime.diagnostics", show_dialog=False)
        self.show_window()
        if hasattr(self.window, "tabs") and hasattr(self.window, "health_screen"):
            self.window.tabs.setCurrentWidget(self.window.health_screen)

    def enable_autostart(self) -> None:
        self._execute_runtime_capability("runtime.enable_autostart")

    def disable_autostart(self) -> None:
        self._execute_runtime_capability("runtime.disable_autostart")

    def emergency_stop(self) -> None:
        self.runtime.broker.trigger_emergency_stop(source="tray")
        QMessageBox.information(self.window, "Emergency Stop", "Wywołano zatrzymanie awaryjne (Emergency Stop).")
        self.window.refresh_status_labels()

    def _execute_runtime_capability(self, capability_id: str, *, show_dialog: bool = True) -> dict:
        result = self.runtime.aris_core().execute_capability(capability_id, source="gui")
        if result.get("status") == "NEEDS_CONFIRMATION":
            accepted, kind = request_action_confirmation(
                self.window,
                str(result.get("message", "Confirm runtime action.")),
                str(result.get("details", {}).get("data", {}).get("required_confirmation") or "popup"),
            )
            if accepted:
                result = self.runtime.aris_core().execute_capability(
                    capability_id,
                    source="gui",
                    confirmed=True,
                    confirmation_kind=kind,
                )
        if hasattr(self.window, "record_action_status"):
            self.window.record_action_status(result)
        if hasattr(self.window, "refresh_status_labels"):
            self.window.refresh_status_labels()
        if show_dialog:
            QMessageBox.information(self.window, "A.R.I.S. Runtime", str(result.get("message", "Unknown status")))
        return result
