"""Show the 2 px focus ring only when focus arrived from the keyboard."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QApplication, QComboBox, QLineEdit, QPlainTextEdit, QTextEdit

KEYBOARD = (
    Qt.FocusReason.TabFocusReason,
    Qt.FocusReason.BacktabFocusReason,
    Qt.FocusReason.ShortcutFocusReason,
)
INPUTS = (QLineEdit, QPlainTextEdit, QTextEdit, QComboBox)


class InputFocusFilter(QObject):
    def eventFilter(self, watched, event) -> bool:
        event_type = event.type()
        if event_type in (QEvent.Type.FocusIn, QEvent.Type.FocusOut) and isinstance(watched, INPUTS):
            keyboard = (
                event_type == QEvent.Type.FocusIn
                and event.reason() in KEYBOARD
            )
            watched.setProperty("keyboardFocus", keyboard)
            watched.style().unpolish(watched)
            watched.style().polish(watched)
            watched.update()
        return False


def install_input_focus_filter(app: QApplication) -> None:
    if getattr(app, "_naiwa_input_focus_filter", None) is None:
        app._naiwa_input_focus_filter = InputFocusFilter(app)
        app.installEventFilter(app._naiwa_input_focus_filter)
