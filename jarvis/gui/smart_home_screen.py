from __future__ import annotations

import json

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from jarvis.backend.orchestrator import JarvisRuntime


class SmartHomeScreen(QWidget):
    """A real status/control surface; advanced alias/scene editing remains CLI-first."""

    def __init__(self, runtime: JarvisRuntime) -> None:
        super().__init__()
        self.runtime = runtime
        self.summary = QLabel("Smart Home status not loaded.")
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Field", "Value"])
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)

        refresh = QPushButton("Test Connection")
        refresh.clicked.connect(self.refresh)
        discover = QPushButton("Discover Devices")
        discover.clicked.connect(self.discover)
        disable = QPushButton("Disable Smart Home")
        disable.clicked.connect(self.disable)
        controls = QHBoxLayout()
        controls.addWidget(refresh)
        controls.addWidget(discover)
        controls.addWidget(disable)
        controls.addStretch(1)

        layout = QVBoxLayout(self)
        layout.addWidget(self.summary)
        layout.addLayout(controls)
        layout.addWidget(self.table)
        layout.addWidget(self.output)
        self.refresh()

    def refresh(self) -> None:
        result = self.runtime.broker.execute("smart_home.status", original_command="gui smart home status")
        data = result.data
        self.summary.setText(f"Smart Home: {data.get('status', result.status.value)} | GUI: PARTIAL")
        rows = [
            ("Home Assistant", data.get("home_assistant", {}).get("status", "")),
            ("URL configured", data.get("config", {}).get("home_assistant_url_configured", False)),
            ("Secure token", data.get("token", {}).get("configured", False)),
            ("Entities", data.get("entity_count", 0)),
            ("Rooms", data.get("room_count", 0)),
            ("Scenes", data.get("scene_count", 0)),
            ("Privacy Mode", data.get("privacy_mode", True)),
            ("Last action", data.get("last_successful_action", "")),
            ("Last error", data.get("last_error", "")),
        ]
        self.table.setRowCount(len(rows))
        for row, (name, value) in enumerate(rows):
            self.table.setItem(row, 0, QTableWidgetItem(str(name)))
            self.table.setItem(row, 1, QTableWidgetItem(str(value)))
        self.output.setPlainText(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))

    def discover(self) -> None:
        result = self.runtime.broker.execute("smart_home.discover", original_command="gui smart home discovery")
        self.output.setPlainText(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        self.refresh()

    def disable(self) -> None:
        result = self.runtime.broker.execute("smart_home.disable", original_command="gui disable smart home")
        self.output.setPlainText(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        self.refresh()
