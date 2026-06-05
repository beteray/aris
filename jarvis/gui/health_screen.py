from __future__ import annotations

from PySide6.QtWidgets import (
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from jarvis.backend.orchestrator import JarvisRuntime


class HealthScreen(QWidget):
    def __init__(self, runtime: JarvisRuntime) -> None:
        super().__init__()
        self.runtime = runtime
        self.summary_label = QLabel("Health not loaded yet.")
        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.clicked.connect(self.refresh)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Module", "Status", "Message"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)

        layout = QVBoxLayout(self)
        layout.addWidget(self.summary_label)
        layout.addWidget(self.refresh_button)
        layout.addWidget(self.table)
        self.refresh()

    def refresh(self) -> None:
        report = self.runtime.health_monitor.run_checks()
        data = report.to_dict()
        self.summary_label.setText(str(data["summary"]))
        checks = data["checks"]
        self.table.setRowCount(len(checks))
        for row, check in enumerate(checks):
            self.table.setItem(row, 0, QTableWidgetItem(str(check["name"])))
            self.table.setItem(row, 1, QTableWidgetItem(str(check["status"])))
            self.table.setItem(row, 2, QTableWidgetItem(str(check["message"])))
