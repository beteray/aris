from __future__ import annotations

from PySide6.QtWidgets import QInputDialog, QMessageBox, QWidget


def request_action_confirmation(parent: QWidget, message: str, required_kind: str | None) -> tuple[bool, str | None]:
    kind = required_kind or "popup"
    if kind == "typed":
        text, accepted = QInputDialog.getText(
            parent,
            "Typed confirmation",
            f"{message}\n\nType CONFIRM to continue:",
        )
        return (accepted and text == "CONFIRM", "typed")

    response = QMessageBox.question(
        parent,
        "Confirm action",
        message,
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    if response == QMessageBox.StandardButton.Yes:
        return True, "popup" if kind in {"popup", "voice"} else kind
    return False, kind
