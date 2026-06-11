from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QThreadPool, QTimer, Qt
from PySide6.QtGui import QAction, QKeySequence, QTextCursor
from PySide6.QtWidgets import (
    QComboBox,
    QCheckBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from jarvis.backend.orchestrator import JarvisRuntime
from jarvis.gui.action_confirmation import request_action_confirmation
from jarvis.gui.command_palette import CommandPalette
from jarvis.gui.chat_worker import ChatRequestWorker
from jarvis.gui.health_screen import HealthScreen
from jarvis.gui.smart_home_screen import SmartHomeScreen


class MainWindow(QMainWindow):
    def __init__(self, runtime: JarvisRuntime) -> None:
        super().__init__()
        self.runtime = runtime
        self.setWindowTitle("A.R.I.S. — Adaptive Reasoning & Integrated System")
        self.resize(900, 640)
        self.advanced_visible = False
        self.thread_pool = QThreadPool.globalInstance()
        self.active_chat_worker: ChatRequestWorker | None = None
        self.active_chat_request_id: str | None = None
        self.chat_stage_message = ""
        self.chat_stage_dots = 0
        self.chat_stage_timer = QTimer(self)
        self.chat_stage_timer.setInterval(450)
        self.chat_stage_timer.timeout.connect(self._animate_chat_stage)

        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["SAFE", "ASSIST", "CONTROL", "ADMIN"])
        self.mode_combo.setCurrentText(self.runtime.broker.state.mode.value)
        self.mode_combo.currentTextChanged.connect(self.change_mode)

        self.mode_label = QLabel()
        self.emergency_label = QLabel()
        self.model_label = QLabel()
        self.android_label = QLabel()
        self.request_label = QLabel()
        self.runtime_label = QLabel()
        self.last_action_label = QLabel("Last action: none")
        self.context_choice_buttons: list[QPushButton] = []

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_chat_tab(), "Chat")
        self.tabs.addTab(self._build_commands_tab(), "Commands")
        self.tabs.addTab(self._build_tools_tab(), "Tools")
        self.tabs.addTab(self._build_apps_tab(), "Apps")
        self.tabs.addTab(self._build_android_tab(), "Android")
        self.tabs.addTab(SmartHomeScreen(self.runtime), "Smart Home")
        self.tabs.addTab(self._build_ai_models_tab(), "AI Models")
        self.tabs.addTab(self._build_connectors_tab(), "Connectors")
        self.tabs.addTab(self._build_files_tab(), "Files")
        self.tabs.addTab(self._build_logs_tab(), "Logs")
        self.health_screen = HealthScreen(self.runtime)
        self.tabs.addTab(self.health_screen, "Health")
        self.set_advanced_visible(False)

        root = QWidget()
        root_layout = QVBoxLayout(root)
        root_layout.addLayout(self._build_top_bar())
        root_layout.addWidget(self.tabs)
        self.setCentralWidget(root)

        palette_action = QAction("Command Palette", self)
        palette_action.setShortcut(QKeySequence("Ctrl+K"))
        palette_action.triggered.connect(self.open_command_palette)
        self.addAction(palette_action)

        self.refresh_status_labels()
        self.statusBar().showMessage("A.R.I.S. gotowy")
        self.setStyleSheet(self._dark_stylesheet())

    def _build_top_bar(self) -> QHBoxLayout:
        layout = QHBoxLayout()
        layout.addWidget(QLabel("Mode"))
        layout.addWidget(self.mode_combo)
        layout.addWidget(self.mode_label)
        layout.addWidget(self.model_label)
        layout.addWidget(self.android_label)
        layout.addWidget(self.request_label)
        layout.addWidget(self.runtime_label)
        layout.addWidget(self.last_action_label)
        layout.addStretch(1)
        stop_button = QPushButton("Emergency Stop")
        stop_button.clicked.connect(self.emergency_stop)
        layout.addWidget(stop_button)
        self.advanced_button = QPushButton("Advanced")
        self.advanced_button.clicked.connect(self.toggle_advanced)
        layout.addWidget(self.advanced_button)
        layout.addWidget(self.emergency_label)
        return layout

    def _build_chat_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        self.chat_log = QTextEdit()
        self.chat_log.setReadOnly(True)
        self.chat_input = QLineEdit()
        self.chat_input.setPlaceholderText("Napisz do A.R.I.S. lub użyj: status, stop, pomoc")
        self.chat_input.returnPressed.connect(self.send_chat)
        self.chat_stage_label = QLabel("Gotowy")
        self.chat_send_button = QPushButton("Wyślij")
        self.chat_send_button.clicked.connect(self.send_chat)
        self.chat_cancel_button = QPushButton("Anuluj")
        self.chat_cancel_button.clicked.connect(self.cancel_active_chat)
        self.chat_cancel_button.setEnabled(False)
        mic_button = QPushButton("Mic")
        mic_button.setToolTip("Push to talk status")
        mic_button.clicked.connect(self.show_voice_status)
        row = QHBoxLayout()
        row.addWidget(self.chat_input)
        row.addWidget(mic_button)
        row.addWidget(self.chat_send_button)
        row.addWidget(self.chat_cancel_button)
        layout.addWidget(self.chat_log)
        layout.addWidget(self.chat_stage_label)
        layout.addLayout(row)
        return tab

    def set_advanced_visible(self, visible: bool) -> None:
        self.advanced_visible = visible
        for index in range(1, self.tabs.count()):
            self.tabs.setTabVisible(index, visible)
        if visible and hasattr(self, "advanced_button"):
            self.advanced_button.setText("Simple")
        elif hasattr(self, "advanced_button"):
            self.advanced_button.setText("Advanced")

    def toggle_advanced(self) -> None:
        self.set_advanced_visible(not self.advanced_visible)

    def show_voice_status(self) -> None:
        result = self.runtime.broker.execute("voice.status", original_command="gui voice status").to_dict()
        status = result.get("data", {}).get("stt", {}).get("status") or result.get("status")
        message = result.get("message", "Voice status unavailable.")
        self.chat_log.append(f"A.R.I.S.: Głos: {status}. {message}")
        self.record_action_status(result)

    def _build_commands_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        self.command_input = QLineEdit()
        self.command_input.setPlaceholderText("Natural command, e.g. Odpal notepad i zapisz notatkę: test")
        self.command_input.returnPressed.connect(self.run_natural_command)
        self.simulate_checkbox = QCheckBox("Simulation mode")
        run_button = QPushButton("Run Command")
        run_button.clicked.connect(self.run_natural_command)
        parse_button = QPushButton("Parse Only")
        parse_button.clicked.connect(self.parse_natural_command)
        undo_button = QPushButton("Undo Last")
        undo_button.clicked.connect(self.undo_last)

        row = QHBoxLayout()
        row.addWidget(self.command_input)
        row.addWidget(self.simulate_checkbox)
        row.addWidget(parse_button)
        row.addWidget(run_button)
        row.addWidget(undo_button)

        self.command_output = QPlainTextEdit()
        self.command_output.setReadOnly(True)
        self.context_choice_layout = QHBoxLayout()
        layout.addLayout(row)
        layout.addLayout(self.context_choice_layout)
        layout.addWidget(QLabel("Command result"))
        layout.addWidget(self.command_output)
        return tab

    def _build_tools_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        status_button = QPushButton("System Status")
        status_button.clicked.connect(lambda: self.run_tool("system.status", {}))
        layout.addWidget(status_button)

        form = QFormLayout()
        self.app_input = QLineEdit("notepad")
        launch_button = QPushButton("Launch App")
        launch_button.clicked.connect(lambda: self.run_tool("app.launch", {"app": self.app_input.text()}))
        form.addRow("App", self._row_widget(self.app_input, launch_button))

        self.url_input = QLineEdit("https://example.com")
        open_url_button = QPushButton("Open URL")
        open_url_button.clicked.connect(lambda: self.run_tool("browser.open_url", {"url": self.url_input.text()}))
        form.addRow("URL", self._row_widget(self.url_input, open_url_button))

        self.note_title = QLineEdit("Jarvis note")
        self.note_content = QPlainTextEdit()
        self.note_content.setFixedHeight(90)
        save_note_button = QPushButton("Save Note")
        save_note_button.clicked.connect(
            lambda: self.run_tool(
                "notes.create",
                {"title": self.note_title.text(), "content": self.note_content.toPlainText()},
            )
        )
        form.addRow("Note title", self.note_title)
        form.addRow("Note text", self.note_content)
        form.addRow("", save_note_button)
        layout.addLayout(form)

        self.tool_output = QPlainTextEdit()
        self.tool_output.setReadOnly(True)
        layout.addWidget(QLabel("Tool result"))
        layout.addWidget(self.tool_output)
        return tab

    def _build_apps_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        controls = QHBoxLayout()
        refresh_button = QPushButton("Refresh Apps")
        refresh_button.clicked.connect(self.refresh_apps)
        launch_button = QPushButton("Launch Selected")
        launch_button.clicked.connect(self.launch_selected_app_connector)
        controls.addWidget(refresh_button)
        controls.addWidget(launch_button)
        controls.addStretch(1)

        self.apps_table = QTableWidget(0, 4)
        self.apps_table.setHorizontalHeaderLabels(["ID", "App", "Status", "Message"])

        builder_form = QFormLayout()
        self.builder_name = QLineEdit()
        self.builder_name.setPlaceholderText("My App")
        self.builder_executable = QLineEdit()
        self.builder_executable.setPlaceholderText("C:/path/to/app.exe")
        self.builder_process = QLineEdit()
        self.builder_process.setPlaceholderText("app.exe")
        self.builder_fallback = QLineEdit()
        self.builder_fallback.setPlaceholderText("optional command on PATH")
        create_button = QPushButton("Create Experimental Connector")
        create_button.clicked.connect(self.create_custom_connector)
        builder_form.addRow("Name", self.builder_name)
        builder_form.addRow("Executable", self.builder_executable)
        builder_form.addRow("Process", self.builder_process)
        builder_form.addRow("Fallback", self.builder_fallback)
        builder_form.addRow("", create_button)

        self.apps_output = QPlainTextEdit()
        self.apps_output.setReadOnly(True)
        layout.addLayout(controls)
        layout.addWidget(self.apps_table)
        layout.addLayout(builder_form)
        layout.addWidget(QLabel("Apps result"))
        layout.addWidget(self.apps_output)
        return tab

    def _build_android_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        controls = QHBoxLayout()
        refresh_button = QPushButton("Refresh Android")
        refresh_button.clicked.connect(self.refresh_android)
        status_button = QPushButton("Status Tool")
        status_button.clicked.connect(lambda: self.run_android_tool("android.status", {}))
        localsend_button = QPushButton("Launch LocalSend")
        localsend_button.clicked.connect(lambda: self.run_android_tool("android.localsend_launch", {}))
        scrcpy_button = QPushButton("Launch scrcpy")
        scrcpy_button.clicked.connect(self.launch_scrcpy_with_confirmation)
        controls.addWidget(refresh_button)
        controls.addWidget(status_button)
        controls.addWidget(localsend_button)
        controls.addWidget(scrcpy_button)
        controls.addStretch(1)

        self.android_status_table = QTableWidget(0, 3)
        self.android_status_table.setHorizontalHeaderLabels(["Bridge", "Status", "Message"])

        send_row = QHBoxLayout()
        self.android_text_input = QLineEdit()
        self.android_text_input.setPlaceholderText("Text to send to Android")
        send_button = QPushButton("Send Text")
        send_button.clicked.connect(
            lambda: self.run_android_tool(
                "android.send_text",
                {"title": "Jarvis", "message": self.android_text_input.text()},
            )
        )
        send_row.addWidget(self.android_text_input)
        send_row.addWidget(send_button)

        self.android_output = QPlainTextEdit()
        self.android_output.setReadOnly(True)
        layout.addLayout(controls)
        layout.addWidget(self.android_status_table)
        layout.addLayout(send_row)
        layout.addWidget(QLabel("Android result"))
        layout.addWidget(self.android_output)
        return tab

    def _build_ai_models_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        controls = QHBoxLayout()
        refresh_button = QPushButton("Refresh Models")
        refresh_button.clicked.connect(self.refresh_ai_models)
        test_button = QPushButton("Test MAIN_CHAT")
        test_button.clicked.connect(self.test_main_model)
        controls.addWidget(refresh_button)
        controls.addWidget(test_button)
        controls.addStretch(1)

        self.ai_model_status_label = QLabel("AI model status not loaded yet.")
        self.ai_roles_table = QTableWidget(0, 9)
        self.ai_roles_table.setHorizontalHeaderLabels(
            ["Role", "Configured", "Installed", "Role Status", "Workflow", "Test", "Selected", "Fallback", "Message"]
        )
        self.ai_models_output = QPlainTextEdit()
        self.ai_models_output.setReadOnly(True)
        self.ai_pull_commands = QPlainTextEdit()
        self.ai_pull_commands.setReadOnly(True)
        self.ai_pull_commands.setFixedHeight(110)

        layout.addLayout(controls)
        layout.addWidget(self.ai_model_status_label)
        layout.addWidget(self.ai_roles_table)
        layout.addWidget(QLabel("Installed models and details"))
        layout.addWidget(self.ai_models_output)
        layout.addWidget(QLabel("Recommended pull commands for missing models"))
        layout.addWidget(self.ai_pull_commands)
        return tab

    def _build_connectors_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        refresh_button = QPushButton("Refresh Connectors")
        refresh_button.clicked.connect(self.refresh_connectors)
        self.connectors_table = QTableWidget(0, 3)
        self.connectors_table.setHorizontalHeaderLabels(["Connector", "Status", "Message"])
        layout.addWidget(refresh_button)
        layout.addWidget(self.connectors_table)
        return tab

    def _build_files_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        controls = QHBoxLayout()
        allowed_button = QPushButton("Allowed")
        allowed_button.clicked.connect(self.refresh_allowed_files)
        list_button = QPushButton("List")
        list_button.clicked.connect(self.list_file_folder)
        search_button = QPushButton("Search")
        search_button.clicked.connect(self.search_files)
        controls.addWidget(allowed_button)
        controls.addWidget(list_button)
        controls.addWidget(search_button)
        controls.addStretch(1)

        form = QFormLayout()
        self.files_path_input = QLineEdit("project")
        self.files_query_input = QLineEdit("config")
        form.addRow("Path", self.files_path_input)
        form.addRow("Query", self.files_query_input)

        self.files_output = QPlainTextEdit()
        self.files_output.setReadOnly(True)
        layout.addLayout(controls)
        layout.addLayout(form)
        layout.addWidget(QLabel("File manager result"))
        layout.addWidget(self.files_output)
        return tab

    def _build_logs_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        refresh_button = QPushButton("Refresh Actions Log")
        refresh_button.clicked.connect(self.refresh_logs)
        open_logs_button = QPushButton("Open Runtime Logs Folder")
        open_logs_button.clicked.connect(self.open_runtime_logs)
        row = QHBoxLayout()
        row.addWidget(refresh_button)
        row.addWidget(open_logs_button)
        row.addStretch(1)
        self.logs_view = QPlainTextEdit()
        self.logs_view.setReadOnly(True)
        self.errors_view = QPlainTextEdit()
        self.errors_view.setReadOnly(True)
        self.errors_view.setFixedHeight(130)
        layout.addLayout(row)
        layout.addWidget(QLabel("Recent errors"))
        layout.addWidget(self.errors_view)
        layout.addWidget(QLabel("Actions log"))
        layout.addWidget(self.logs_view)
        return tab

    def _row_widget(self, field: QWidget, button: QPushButton) -> QWidget:
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(field)
        layout.addWidget(button)
        return widget

    def clear_context_choices(self) -> None:
        for button in self.context_choice_buttons:
            self.context_choice_layout.removeWidget(button)
            button.deleteLater()
        self.context_choice_buttons = []

    def render_context_choices(self, result: dict[str, object]) -> None:
        self.clear_context_choices()
        parsed = result.get("parsed") if isinstance(result, dict) else None
        if not isinstance(parsed, dict):
            parsed = result
        if not isinstance(parsed, dict) or parsed.get("clarification_type") != "context_choice":
            return
        choices = parsed.get("clarification_choices", [])
        if not isinstance(choices, list):
            return
        for choice in choices:
            if not isinstance(choice, dict):
                continue
            choice_id = str(choice.get("id", ""))
            label = str(choice.get("label", choice_id))
            if not choice_id:
                continue
            button = QPushButton(label)
            button.clicked.connect(lambda _checked=False, item_id=choice_id: self.choose_context_choice(item_id))
            self.context_choice_layout.addWidget(button)
            self.context_choice_buttons.append(button)

    def choose_context_choice(self, choice_id: str) -> None:
        result = self.runtime.choose_context_candidate(choice_id)
        self.command_output.setPlainText(json.dumps(result, indent=2, ensure_ascii=False))
        self.render_context_choices(result)
        self.record_action_status(result)
        self.refresh_status_labels()
        self.refresh_logs()
        self.health_screen.refresh()

    def record_action_status(self, result: dict[str, object]) -> None:
        status = str(result.get("status", "UNKNOWN")) if isinstance(result, dict) else "UNKNOWN"
        feedback = self.extract_feedback(result)
        if feedback:
            self.last_action_label.setText(f"Last: {status} - {feedback.get('human_message', '')}")
        else:
            message = str(result.get("message", "")) if isinstance(result, dict) else ""
            self.last_action_label.setText(f"Last: {status} - {message[:90]}")

    def extract_feedback(self, result: dict[str, object]) -> dict[str, object] | None:
        if not isinstance(result, dict):
            return None
        data = result.get("data")
        if isinstance(data, dict) and isinstance(data.get("feedback"), dict):
            return data["feedback"]
        items = result.get("items")
        if isinstance(items, list):
            for item in reversed(items):
                if not isinstance(item, dict):
                    continue
                action_result = item.get("result")
                if not isinstance(action_result, dict):
                    continue
                feedback = self.extract_feedback(action_result)
                if feedback:
                    return feedback
        return None

    def change_mode(self, mode: str) -> None:
        try:
            self.runtime.set_mode(mode)
            self.refresh_status_labels()
        except Exception as exc:
            QMessageBox.warning(self, "Mode error", str(exc))

    def send_chat(self) -> None:
        text = self.chat_input.text().strip()
        if not text:
            return
        if self.active_chat_worker is not None:
            normalized = text.casefold().strip(" .,!?:;")
            if normalized in {"stop", "zatrzymaj", "anuluj", "cancel"}:
                self.chat_input.clear()
                self.chat_log.append(f"You: {text}")
                self.cancel_active_chat()
                result = self.runtime.handle_user_input(text, source="gui")
                self.chat_log.append(f"A.R.I.S. [{result.get('status', '')}]: {result.get('message', '')}")
            else:
                self.statusBar().showMessage("PARTIAL: Poczekaj lub anuluj aktywne żądanie.")
            return
        self.chat_input.clear()
        self.chat_log.append(f"You: {text}")
        request_id = self.runtime.runtime_activity.begin(text, "gui")
        worker = ChatRequestWorker(self.runtime, request_id, text)
        worker.signals.stage.connect(self._on_chat_stage)
        worker.signals.result.connect(self._on_chat_result)
        worker.signals.error.connect(self._on_chat_error)
        worker.signals.finished.connect(self._on_chat_finished)
        self.active_chat_request_id = request_id
        self.active_chat_worker = worker
        self._set_chat_busy(True)
        self.chat_stage_message = "A.R.I.S. myśli"
        self.chat_stage_dots = 0
        self.chat_log.append("A.R.I.S. myśli...")
        self.chat_stage_timer.start()
        self.thread_pool.start(worker)

    def _on_chat_stage(self, request_id: str, state: str, message: str) -> None:
        if request_id != self.active_chat_request_id:
            return
        self.chat_stage_message = message.rstrip(".")
        self.chat_stage_label.setText(f"{state}: {message}")
        self._replace_chat_placeholder(message)
        self.refresh_status_labels()

    def _on_chat_result(self, request_id: str, result: dict[str, object]) -> None:
        if request_id != self.active_chat_request_id:
            return
        status = str(result.get("status", ""))
        self._replace_chat_placeholder(f"A.R.I.S. [{status}]: {result.get('message', status)}")
        suggested = result.get("suggested_next_step")
        if suggested:
            self.chat_log.append(f"Następny krok: {suggested}")
        self.record_action_status(result)
        self.statusBar().showMessage(f"{status}: {result.get('message', status)}"[:160])
        self.refresh_logs()
        self._clear_active_chat(request_id)

    def _on_chat_error(self, request_id: str, error: str) -> None:
        if request_id != self.active_chat_request_id:
            return
        self._replace_chat_placeholder(f"A.R.I.S. [FAILED]: {error}")
        self.statusBar().showMessage(f"FAILED: {error}"[:160])
        self._clear_active_chat(request_id)

    def _on_chat_finished(self, request_id: str) -> None:
        if request_id == self.active_chat_request_id and self.runtime.runtime_activity.status()["active_request"] is None:
            self._clear_active_chat(request_id)

    def cancel_active_chat(self) -> None:
        request_id = self.active_chat_request_id
        if request_id is None:
            self.statusBar().showMessage("CANCELLED: Brak aktywnego żądania.")
            return
        if self.active_chat_worker is not None:
            self.active_chat_worker.cancel()
        else:
            self.runtime.runtime_activity.cancel(request_id)
        self._replace_chat_placeholder(
            "A.R.I.S. [CANCELLED]: Anulowano oczekiwanie. Trwające żądanie może zakończyć się w tle."
        )
        self.statusBar().showMessage("CANCELLED: późny wynik zostanie zignorowany.")
        self._clear_active_chat(request_id)

    def _clear_active_chat(self, request_id: str) -> None:
        if request_id != self.active_chat_request_id:
            return
        self.chat_stage_timer.stop()
        self.active_chat_worker = None
        self.active_chat_request_id = None
        self.chat_stage_message = ""
        self.chat_stage_label.setText("Gotowy")
        self._set_chat_busy(False)
        self.refresh_status_labels()

    def _set_chat_busy(self, busy: bool) -> None:
        self.chat_send_button.setEnabled(not busy)
        self.chat_cancel_button.setEnabled(busy)

    def _animate_chat_stage(self) -> None:
        if self.active_chat_request_id is None or not self.chat_stage_message:
            return
        self.chat_stage_dots = (self.chat_stage_dots + 1) % 4
        self._replace_chat_placeholder(f"{self.chat_stage_message}{'.' * self.chat_stage_dots}")

    def _replace_chat_placeholder(self, text: str) -> None:
        cursor = self.chat_log.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.select(QTextCursor.SelectionType.BlockUnderCursor)
        cursor.insertText(text)
        self.chat_log.setTextCursor(cursor)
        self.chat_log.ensureCursorVisible()

    def parse_natural_command(self) -> None:
        text = self.command_input.text().strip()
        if not text:
            return
        result = self.runtime.parse_command(text)
        self.command_output.setPlainText(json.dumps(result, indent=2, ensure_ascii=False))
        self.render_context_choices(result)
        self.record_action_status(result)
        self.refresh_logs()

    def run_natural_command(self) -> None:
        text = self.command_input.text().strip()
        if not text:
            return
        result = self.runtime.handle_natural_command(text, simulate=self.simulate_checkbox.isChecked())
        if result.get("pending_confirmation"):
            pending = result["pending_confirmation"]
            action = pending.get("action", {}) if isinstance(pending, dict) else {}
            message = f"{action.get('intent')} {action.get('target') or ''}".strip()
            accepted, kind = request_action_confirmation(
                self,
                f"{message}\n\n{result.get('message')}",
                action.get("required_confirmation"),
            )
            if accepted:
                result = {
                    "initial": result,
                    "confirmation": self.runtime.confirm_pending_action(
                        confirmed=True,
                        confirmation_kind=kind,
                        pending_id=str(pending.get("id", "")) or None,
                    ),
                }
        self.command_output.setPlainText(json.dumps(result, indent=2, ensure_ascii=False))
        self.render_context_choices(result)
        self.record_action_status(result)
        self.refresh_status_labels()
        self.refresh_logs()
        self.health_screen.refresh()

    def undo_last(self) -> None:
        result = self.runtime.undo_last()
        self.command_output.setPlainText(json.dumps(result, indent=2, ensure_ascii=False))
        self.record_action_status(result)
        self.refresh_status_labels()
        self.refresh_logs()

    def run_tool(self, name: str, args: dict[str, object]) -> None:
        result = self.runtime.broker.execute(name, args=args)
        data = result.to_dict()
        self.tool_output.setPlainText(json.dumps(data, indent=2, ensure_ascii=False))
        self.record_action_status(data)
        self.refresh_status_labels()
        self.refresh_logs()
        self.health_screen.refresh()

    def run_android_tool(self, name: str, args: dict[str, object]) -> None:
        result = self.runtime.broker.execute(name, args=args)
        data = result.to_dict()
        self.android_output.setPlainText(json.dumps(data, indent=2, ensure_ascii=False))
        self.record_action_status(data)
        self.refresh_android()
        self.refresh_status_labels()
        self.refresh_logs()
        self.health_screen.refresh()

    def refresh_apps(self) -> None:
        result = self.runtime.broker.execute("app_connector.list")
        connectors = result.data.get("connectors", []) if isinstance(result.data, dict) else []
        self.apps_table.setRowCount(len(connectors))
        for row, connector in enumerate(connectors):
            health = connector.get("health", {}) if isinstance(connector, dict) else {}
            self.apps_table.setItem(row, 0, QTableWidgetItem(str(connector.get("connector_id", ""))))
            self.apps_table.setItem(row, 1, QTableWidgetItem(str(connector.get("display_name", ""))))
            self.apps_table.setItem(row, 2, QTableWidgetItem(str(health.get("status", ""))))
            self.apps_table.setItem(row, 3, QTableWidgetItem(str(health.get("message", ""))))
        self.apps_output.setPlainText(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))

    def selected_app_connector_id(self) -> str:
        row = self.apps_table.currentRow()
        if row < 0:
            return ""
        item = self.apps_table.item(row, 0)
        return "" if item is None else item.text()

    def launch_selected_app_connector(self) -> None:
        connector_id = self.selected_app_connector_id()
        if not connector_id:
            QMessageBox.information(self, "App connector", "Select an app connector first.")
            return
        result = self.runtime.broker.execute("app_connector.launch", args={"connector_id": connector_id})
        self.apps_output.setPlainText(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        self.record_action_status(result.to_dict())
        self.refresh_status_labels()
        self.refresh_logs()
        self.health_screen.refresh()

    def create_custom_connector(self) -> None:
        result = self.runtime.broker.execute(
            "connector_builder.create",
            args={
                "name": self.builder_name.text(),
                "executable": self.builder_executable.text(),
                "process_name": self.builder_process.text(),
                "fallback_command": self.builder_fallback.text(),
            },
        )
        self.apps_output.setPlainText(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        self.record_action_status(result.to_dict())
        self.refresh_apps()
        self.refresh_logs()

    def launch_scrcpy_with_confirmation(self) -> None:
        result = self.runtime.broker.execute("android.scrcpy_launch", args={})
        if result.requires_confirmation:
            accepted, kind = request_action_confirmation(self, result.message, result.required_confirmation)
            if accepted:
                result = self.runtime.broker.execute(
                    "android.scrcpy_launch",
                    args={},
                    confirmed=True,
                    confirmation_kind=kind,
                )
        self.android_output.setPlainText(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        self.record_action_status(result.to_dict())
        self.refresh_android()
        self.refresh_status_labels()
        self.refresh_logs()

    def open_command_palette(self) -> None:
        dialog = CommandPalette(self.runtime, self, on_result=lambda _: self.refresh_logs())
        dialog.exec()
        self.refresh_status_labels()
        self.health_screen.refresh()

    def emergency_stop(self) -> None:
        if self.active_chat_request_id is not None:
            self.cancel_active_chat()
        result = self.runtime.broker.trigger_emergency_stop(source="gui")
        self.refresh_status_labels()
        self.tool_output.setPlainText(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        self.record_action_status(result.to_dict())

    def refresh_status_labels(self) -> None:
        mode = self.runtime.broker.state.mode.value
        self.mode_label.setText(f"Current: {mode}")
        self.emergency_label.setText(
            "Emergency: ACTIVE" if self.runtime.broker.state.emergency_stop_active else "Emergency: clear"
        )
        model_runtime = self.runtime.model_runtime.status()
        ollama_status = model_runtime["ollama_server"]["status"]
        self.model_label.setText(f"Ollama: {ollama_status} / model {model_runtime['state']}")
        self.android_label.setText("Android: odśwież w panelu")
        activity = self.runtime.runtime_activity.status()
        self.request_label.setText(f"Request: {activity['active_request_state']}")

        from jarvis.backend import windows_runtime
        r_status = windows_runtime.runtime_status()
        b_running = "Backend: RUNNING" if r_status["backend_running"] else "Backend: STOPPED"
        a_status = "Autostart: ON" if r_status["autostart_enabled"] else "Autostart: OFF"
        self.runtime_label.setText(f"{b_running} | {a_status}")
        self.runtime_label.setToolTip(f"Runtime logs: {r_status['log_path']}")

        self.mode_combo.blockSignals(True)
        self.mode_combo.setCurrentText(mode)
        self.mode_combo.blockSignals(False)

    def refresh_connectors(self) -> None:
        data = self.runtime.connectors.to_dict()
        self.connectors_table.setRowCount(len(data))
        for row, connector in enumerate(data):
            health = connector["health"]
            self.connectors_table.setItem(row, 0, QTableWidgetItem(str(connector["name"])))
            self.connectors_table.setItem(row, 1, QTableWidgetItem(str(health["status"])))
            self.connectors_table.setItem(row, 2, QTableWidgetItem(str(health["message"])))

    def refresh_allowed_files(self) -> None:
        result = self.runtime.broker.execute("files.allowed_folders")
        self.files_output.setPlainText(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))

    def list_file_folder(self) -> None:
        result = self.runtime.broker.execute("files.list_folder", args={"path": self.files_path_input.text()})
        self.files_output.setPlainText(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        self.refresh_logs()

    def search_files(self) -> None:
        result = self.runtime.broker.execute(
            "files.search",
            args={"query": self.files_query_input.text(), "folder": self.files_path_input.text()},
        )
        self.files_output.setPlainText(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        self.refresh_logs()

    def refresh_android(self) -> None:
        report = self.runtime.android_status()
        checks = report["checks"]
        self.android_status_table.setRowCount(len(checks))
        for row, check in enumerate(checks):
            self.android_status_table.setItem(row, 0, QTableWidgetItem(str(check["name"])))
            self.android_status_table.setItem(row, 1, QTableWidgetItem(str(check["status"])))
            self.android_status_table.setItem(row, 2, QTableWidgetItem(str(check["message"])))

    def refresh_ai_models(self) -> None:
        status = self.runtime.model_registry.get_status()
        status.update(self.runtime.ai_workflow_status())
        running = "running" if status["ollama_running"] else "offline"
        self.ai_model_status_label.setText(
            f"Ollama: {running} | {status['ollama_base_url']} | installed: {status['installed_model_count']}"
        )
        roles = status.get("role_statuses", [])
        workflows = status.get("workflows", {})
        self.ai_roles_table.setRowCount(len(roles))
        for row, role in enumerate(roles):
            role_name = str(role.get("role", ""))
            workflow = workflows.get(role_name, {}) if isinstance(workflows, dict) else {}
            test_payload = (
                workflow.get("test_result")
                or workflow.get("last_result")
                or workflow.get("last_test_result")
                or {"status": workflow.get("status", "")}
            )
            test_status = test_payload.get("status", "") if isinstance(test_payload, dict) else ""
            self.ai_roles_table.setItem(row, 0, QTableWidgetItem(str(role.get("role", ""))))
            self.ai_roles_table.setItem(row, 1, QTableWidgetItem(str(role.get("configured_model", ""))))
            self.ai_roles_table.setItem(row, 2, QTableWidgetItem("yes" if role.get("installed") else "no"))
            self.ai_roles_table.setItem(row, 3, QTableWidgetItem(str(role.get("status", ""))))
            self.ai_roles_table.setItem(row, 4, QTableWidgetItem(str(workflow.get("status", ""))))
            self.ai_roles_table.setItem(row, 5, QTableWidgetItem(str(test_status)))
            self.ai_roles_table.setItem(row, 6, QTableWidgetItem(str(role.get("selected_model", ""))))
            self.ai_roles_table.setItem(row, 7, QTableWidgetItem(str(role.get("fallback_model", ""))))
            self.ai_roles_table.setItem(row, 8, QTableWidgetItem(str(workflow.get("message") or role.get("message", ""))))
        self.ai_models_output.setPlainText(json.dumps(status, indent=2, ensure_ascii=False))
        missing = status.get("missing_recommended_models", [])
        if missing:
            self.ai_pull_commands.setPlainText("\n".join(f"ollama pull {model}" for model in missing))
        else:
            self.ai_pull_commands.setPlainText("All recommended Phase 1.8 models are installed.")

    def test_main_model(self) -> None:
        result = self.runtime.model_registry.test_role("MAIN_CHAT")
        self.ai_models_output.setPlainText(json.dumps(result, indent=2, ensure_ascii=False))
        self.refresh_ai_models()

    def open_runtime_logs(self) -> None:
        result = self.runtime.aris_core().execute_capability("runtime.open_logs", source="gui")
        self.record_action_status(result)
        self.refresh_status_labels()

    def refresh_logs(self) -> None:
        path = Path(self.runtime.config.logs_dir) / "actions.jsonl"
        if not path.exists():
            self.logs_view.setPlainText("No actions logged yet.")
            self.errors_view.setPlainText("No action errors logged yet.")
            return
        lines = path.read_text(encoding="utf-8").splitlines()[-60:]
        self.logs_view.setPlainText("\n".join(lines))
        self.refresh_errors(lines)

    def refresh_errors(self, lines: list[str]) -> None:
        summaries: list[str] = []
        for line in reversed(lines):
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if entry.get("event") != "action_result":
                continue
            status = str(entry.get("execution_result", ""))
            if status == "SUCCESS":
                continue
            result = entry.get("result", {})
            feedback = {}
            if isinstance(result, dict):
                data = result.get("data", {})
                if isinstance(data, dict) and isinstance(data.get("feedback"), dict):
                    feedback = data["feedback"]
            module = feedback.get("module_name") or entry.get("tool_or_connector") or "unknown"
            human = feedback.get("human_message") or result.get("message", "") if isinstance(result, dict) else ""
            technical = feedback.get("technical_message") or entry.get("error_message") or ""
            suggested = feedback.get("suggested_next_step") or "Review recent logs."
            summaries.append(f"{status} | {module}\n{human}\nTechnical: {technical}\nNext: {suggested}")
            if len(summaries) >= 5:
                break
        self.errors_view.setPlainText("\n\n".join(summaries) if summaries else "No recent failed actions.")

    def _dark_stylesheet(self) -> str:
        return """
        QWidget {
            background: #101418;
            color: #e8edf2;
            font-size: 13px;
        }
        QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QTableWidget {
            background: #171d23;
            border: 1px solid #2e3a45;
            border-radius: 4px;
            padding: 6px;
        }
        QPushButton {
            background: #276b83;
            border: 1px solid #3a879f;
            border-radius: 4px;
            padding: 7px 10px;
        }
        QPushButton:hover {
            background: #2f7d98;
        }
        QTabBar::tab {
            background: #171d23;
            padding: 8px 12px;
            border: 1px solid #2e3a45;
        }
        QTabBar::tab:selected {
            background: #24313a;
        }
        """
