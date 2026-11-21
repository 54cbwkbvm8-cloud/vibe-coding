"""Show the 2 px focus ring only when focus arrived from the keyboard."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QComboBox, QLineEdit, QPlainTextEdit, QTextEdit

KEYBOARD = (
    Qt.FocusReason.TabFocusReason,
    Qt.FocusReason.BacktabFocusReason,
    Qt.FocusReason.ShortcutFocusReason,
)
INPUTS = (QLineEdit, QPlainTextEdit, QTextEdit, QComboBox)


class InputFocusFilter(QObject):
    def eventFilter(self, watched, event) -> bool:
        if isinstance(watched, INPUTS) and event.type() in (
            QEvent.Type.FocusIn, QEvent.Type.FocusOut
        ):
            keyboard = (
                event.type() == QEvent.Type.FocusIn
                and event.reason() in KEYBOARD
            )
            watched.setProperty("keyboardFocus", keyboard)
            watched.style().unpolish(watched)
            watched.style().polish(watched)
            watched.update()
        return super().eventFilter(watched, event)
