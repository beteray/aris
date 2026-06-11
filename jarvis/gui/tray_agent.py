from __future__ import annotations

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QStyle, QSystemTrayIcon, QWidget

from jarvis.backend.orchestrator import JarvisRuntime


class TrayAgent:
    def __init__(self, runtime: JarvisRuntime, window: QWidget, open_palette_callback) -> None:
        self.runtime = runtime
        self.window = window
        self.available = QSystemTrayIcon.isSystemTrayAvailable()
        self.tray: QSystemTrayIcon | None = None
        if not self.available:
            return

        icon = QApplication.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)
        self.tray = QSystemTrayIcon(icon, window)
        self.tray.setToolTip("A.R.I.S. — Adaptive Reasoning & Integrated System")

        menu = QMenu(window)
        show_action = QAction("Show A.R.I.S.", window)
        show_action.triggered.connect(window.showNormal)
        menu.addAction(show_action)

        palette_action = QAction("Command Palette", window)
        palette_action.triggered.connect(open_palette_callback)
        menu.addAction(palette_action)

        stop_action = QAction("Emergency Stop", window)
        stop_action.triggered.connect(lambda: runtime.broker.trigger_emergency_stop(source="tray"))
        menu.addAction(stop_action)

        quit_action = QAction("Quit", window)
        quit_action.triggered.connect(QApplication.instance().quit)
        menu.addAction(quit_action)

        self.tray.setContextMenu(menu)
        self.tray.show()
