"""Themed information and confirmation dialogs used by application prompts."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QMessageBox

from .design.components import Dialog
from .design.icons import line_icon
from .design.mode import widget_mode
from .design.theme import TOKENS
from .design.theme_manager import ThemeManager


class MessageDialog(Dialog):
    Icon = QMessageBox.Icon
    ButtonRole = QMessageBox.ButtonRole
    StandardButton = QMessageBox.StandardButton

    def __init__(self, parent=None) -> None:
        super().__init__("", parent=parent)
        app = QApplication.instance()
        if app is not None and not app.styleSheet():
            ThemeManager(app).apply()
        self._clicked = None
        self._standard_buttons = {}
        self._severity = self.Icon.NoIcon
        self.heading = self.findChild(QLabel, "dialogTitle")
        self.heading.setTextFormat(Qt.TextFormat.PlainText)
        self.heading.setWordWrap(True)
        self._icon = QLabel()
        self._icon.hide()
        title_layout = QHBoxLayout()
        title_layout.setSpacing(10)
        title_layout.addWidget(self._icon, 0, Qt.AlignmentFlag.AlignTop)
        self.layout().removeWidget(self.heading)
        title_layout.addWidget(self.heading, 1)
        self.layout().insertLayout(0, title_layout)
        self._message = self._paragraph("dialogBody")
        self._details = self._paragraph("messageDetails")
        self._details.setProperty("muted", True)

    def _paragraph(self, object_name: str) -> QLabel:
        label = QLabel()
        label.setObjectName(object_name)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        label.hide()
        self.content.addWidget(label)
        return label

    def setWindowTitle(self, title: str) -> None:
        super().setWindowTitle(title)
        if hasattr(self, "heading"):
            self.heading.setText(title)

    def setTextFormat(self, text_format: Qt.TextFormat) -> None:
        self._message.setTextFormat(text_format)
        self._details.setTextFormat(text_format)

    def setText(self, text: str) -> None:
        self._message.setText(text)
        self._message.setVisible(bool(text))

    def setInformativeText(self, text: str) -> None:
        self._details.setText(text)
        self._details.setVisible(bool(text))

    def setIcon(self, severity: QMessageBox.Icon) -> None:
        self._severity = severity
        self._refresh_icon()

    def setIconPixmap(self, pixmap: QPixmap) -> None:
        self._severity = self.Icon.NoIcon
        self._icon.setPixmap(pixmap)
        self._icon.setVisible(not pixmap.isNull())

    def _refresh_icon(self) -> None:
        if self._severity == self.Icon.NoIcon:
            return
        kind = (
            "error" if self._severity in (self.Icon.Warning, self.Icon.Critical)
            else "info"
        )
        ink = QColor(TOKENS[widget_mode(self)]["text"])
        icon = line_icon(kind, ink, 20)
        self._icon.setPixmap(icon.pixmap(QSize(20, 20), self.devicePixelRatioF()))
        self._icon.show()

    def addButton(self, text: str, role: QMessageBox.ButtonRole):
        accept = role == self.ButtonRole.AcceptRole
        button = self.add_button(text, "primary" if accept else "secondary")
        if not accept and self.buttons.count() > 2:
            self.buttons.removeWidget(button)
            self.buttons.insertWidget(1, button)
        button.clicked.connect(lambda: self._finish(button, accept))
        return button

    def _finish(self, button, accept: bool) -> None:
        self._clicked = button
        self.done(self.DialogCode.Accepted if accept else self.DialogCode.Rejected)

    def clickedButton(self):
        return self._clicked

    def setDefaultButton(self, button) -> None:
        button.setDefault(True)

    def setStandardButtons(self, buttons: QMessageBox.StandardButton) -> None:
        if (buttons & self.StandardButton.Ok
                and self.StandardButton.Ok not in self._standard_buttons):
            button = self.addButton("确定", self.ButtonRole.AcceptRole)
            self._standard_buttons[self.StandardButton.Ok] = button
            self.setDefaultButton(button)

    def button(self, standard_button: QMessageBox.StandardButton):
        return self._standard_buttons.get(standard_button)

    def showEvent(self, event) -> None:
        self._clicked = None
        self._refresh_icon()
        super().showEvent(event)
