from __future__ import annotations

import json
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPlainTextEdit,
    QVBoxLayout,
)

from jarvis.backend.orchestrator import JarvisRuntime


class CommandPalette(QDialog):
    def __init__(
        self,
        runtime: JarvisRuntime,
        parent=None,
        on_result: Callable[[dict[str, object]], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.runtime = runtime
        self.on_result = on_result
        self.setWindowTitle("Command Palette")
        self.setMinimumWidth(520)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)

        self.tool_combo = QComboBox()
        for tool in self.runtime.tools.list_tools():
            self.tool_combo.addItem(tool.name)
        self.tool_combo.currentTextChanged.connect(self._load_example_args)

        self.args_edit = QPlainTextEdit()
        self.args_edit.setPlaceholderText('JSON args, e.g. {"app": "notepad"}')
        self.args_edit.setFixedHeight(110)

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setFixedHeight(160)

        buttons = QDialogButtonBox()
        self.run_button = buttons.addButton("Run", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton("Close", QDialogButtonBox.ButtonRole.RejectRole)
        self.run_button.clicked.connect(self.run_command)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Tool"))
        layout.addWidget(self.tool_combo)
        layout.addWidget(QLabel("Arguments"))
        layout.addWidget(self.args_edit)
        layout.addWidget(buttons)
        layout.addWidget(QLabel("Result"))
        layout.addWidget(self.output)
        self._load_example_args(self.tool_combo.currentText())

    def _load_example_args(self, tool_name: str) -> None:
        examples = {
            "system.status": "{}",
            "notes.list": '{"limit": 10}',
            "notes.create": '{"title": "Jarvis note", "content": "Text to save"}',
            "app.launch": '{"app": "notepad"}',
            "browser.open_url": '{"url": "https://example.com"}',
            "android.ntfy_send": '{"title": "Jarvis", "message": "Test notification"}',
            "android.status": "{}",
            "android.send_text": '{"title": "Jarvis", "message": "Test phone text"}',
            "android.syncthing_send_text": '{"title": "Jarvis", "message": "Syncthing text"}',
            "android.send_file": '{"source": "C:/path/to/file.txt"}',
            "android.adb_status": "{}",
            "android.kdeconnect_ping": "{}",
            "android.kdeconnect_share": '{"target": "https://example.com"}',
            "android.scrcpy_launch": "{}",
            "android.localsend_launch": "{}",
            "app_connector.list": "{}",
            "app_connector.status": '{"connector_id": "discord"}',
            "app_connector.launch": '{"connector_id": "discord"}',
            "vscode.open_path": '{"path": "C:/Users/bizne/Documents/J.A.R.V.I.S"}',
            "connector_builder.create": '{"name": "My App", "executable": "C:/path/to/app.exe", "process_name": "app.exe"}',
            "connector_builder.list": "{}",
            "connector_builder.inspect_process": '{"process_name": "Code.exe"}',
            "connector_builder.teach_macro": '{"connector_id": "custom_my_app", "phrase": "odpal moje app", "expansion": "odpal My App"}',
            "aliases.set": '{"alias": "dc", "target": "Discord"}',
            "aliases.list": "{}",
            "macros.set": '{"name": "odpal setup", "expansion": "Discord, Spotify i OBS"}',
            "macros.list": "{}",
            "undo.last": "{}",
        }
        self.args_edit.setPlainText(examples.get(tool_name, "{}"))

    def run_command(self) -> None:
        try:
            args = json.loads(self.args_edit.toPlainText() or "{}")
            if not isinstance(args, dict):
                raise ValueError("Arguments must be a JSON object.")
            result = self.runtime.broker.execute(self.tool_combo.currentText(), args=args)
            data = result.to_dict()
        except Exception as exc:
            data = {"status": "ERROR", "message": str(exc)}
        self.output.setPlainText(json.dumps(data, indent=2, ensure_ascii=False))
        if self.on_result is not None:
            self.on_result(data)
