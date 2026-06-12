from __future__ import annotations

import sys

from jarvis.backend.orchestrator import create_runtime


def main() -> int:
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        print("PySide6 is not installed. Run install_windows.bat or pip install -r requirements.txt.")
        return 1

    from jarvis.gui.main_window import MainWindow
    from jarvis.gui.tray_agent import TrayAgent

    app = QApplication(sys.argv)
    app.setApplicationName("A.R.I.S. — Adaptive Reasoning & Integrated System")
    app.setQuitOnLastWindowClosed(False)

    runtime = create_runtime()
    runtime.model_runtime.start_background()
    runtime.app_discovery.start_background()
    window = MainWindow(runtime)
    tray = TrayAgent(runtime, window, window.open_command_palette)
    window.tray_agent = tray
    if not tray.available:
        runtime.logger.health({"event": "tray_unavailable", "message": "System tray is not available."})
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
