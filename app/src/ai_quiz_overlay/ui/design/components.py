"""Reusable black-and-white components for the redesign."""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QSlider,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .theme import CONTROL, RADIUS, TOKENS


def repolish(widget: QWidget) -> None:
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def set_role(button: QAbstractButton, role: str) -> None:
    button.setProperty("role", role)
    repolish(button)


class Button(QPushButton):
    def __init__(self, text: str, role: str = "secondary", parent=None) -> None:
        super().__init__(text, parent)
        self.set_role(role)

    def set_role(self, role: str) -> None:
        set_role(self, role)


class IconButton(QToolButton):
    def __init__(self, text: str, tooltip: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setText(text)
        self.setToolTip(tooltip or text)
        self.setMinimumSize(CONTROL["minTarget"], CONTROL["minTarget"])
        self.setCursor(Qt.CursorShape.PointingHandCursor)


class LineIconButton(QAbstractButton):
    """1.5 px monochrome line icons drawn by the widget itself."""

    def __init__(self, kind: str, tooltip: str = "", parent=None) -> None:
        super().__init__(parent)
        self.kind = kind
        self.setToolTip(tooltip)
        self.setFixedSize(32, 32)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def enterEvent(self, event) -> None:
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:
        mode = "dark" if self.palette().color(self.backgroundRole()).lightness() < 128 else "light"
        colors = TOKENS[mode]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.underMouse():
            painter.fillRect(self.rect(), QColor(colors["surfaceAlt"]))
        painter.setPen(QPen(QColor(colors["text"]), 1.5, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        cx, cy = self.width() / 2, self.height() / 2
        if self.kind == "minimize":
            painter.drawLine(int(cx - 6), int(cy), int(cx + 6), int(cy))
        elif self.kind == "tray":
            painter.drawLine(int(cx - 6), int(cy + 4), int(cx + 6), int(cy + 4))
            painter.drawLine(int(cx - 4), int(cy - 4), int(cx), int(cy + 1))
            painter.drawLine(int(cx + 4), int(cy - 4), int(cx), int(cy + 1))
        elif self.kind == "compact":
            painter.drawRect(int(cx - 7), int(cy - 6), 6, 6)
            painter.drawRect(int(cx + 1), int(cy), 6, 6)
        elif self.kind == "pin":
            painter.drawEllipse(QRectF(cx - 4, cy - 7, 8, 8))
            painter.drawLine(int(cx), int(cy + 1), int(cx), int(cy + 7))
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(colors["focus"]), 2))
            painter.drawRect(self.rect().adjusted(1, 1, -2, -2))


class TextInput(QLineEdit):
    def __init__(self, placeholder: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setMinimumHeight(CONTROL["height"])


class TextArea(QPlainTextEdit):
    def __init__(self, placeholder: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setMinimumHeight(96)


class Check(QCheckBox):
    def __init__(self, text: str, parent=None) -> None:
        super().__init__(text, parent)


class Radio(QRadioButton):
    def __init__(self, text: str, parent=None) -> None:
        super().__init__(text, parent)


class Switch(QAbstractButton):
    """Custom-drawn switch; Space toggles it like any abstract button."""

    def __init__(self, checked: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedSize(44, 32)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def sizeHint(self) -> QSize:
        return QSize(44, 32)

    def paintEvent(self, _event) -> None:
        mode = "dark" if self.palette().color(self.backgroundRole()).lightness() < 128 else "light"
        colors = TOKENS[mode]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        track = QRectF(2, 4, self.width() - 4, self.height() - 8)
        if self.isChecked():
            painter.setBrush(QColor(colors["accent"]))
            painter.setPen(QPen(QColor(colors["accent"]), 1))
        else:
            painter.setBrush(QColor(colors["surfaceAlt"]))
            painter.setPen(QPen(QColor(colors["borderStrong"]), 1))
        painter.drawRoundedRect(track, track.height() / 2, track.height() / 2)
        handle = self.height() - 8
        x = self.width() - handle - 4 if self.isChecked() else 4
        painter.setBrush(QColor(colors["accentText"] if self.isChecked() else colors["text"]))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(x, 5, handle, handle))
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(colors["focus"]), 2))
            painter.drawRoundedRect(QRectF(0, 0, self.width() - 1, self.height() - 1), 12, 12)


class Select(QComboBox):
    def __init__(self, items: list[str] | None = None, parent=None) -> None:
        super().__init__(parent)
        if items:
            self.addItems(items)
        self.setMinimumHeight(CONTROL["height"])


class Segmented(QWidget):
    changed = Signal(int)

    def __init__(self, labels: list[str], parent=None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        for index, text in enumerate(labels):
            button = QPushButton(text)
            button.setCheckable(True)
            button.setProperty("role", "segment")
            button.setMinimumHeight(CONTROL["height"])
            if index == 0:
                button.setChecked(True)
            self._group.addButton(button, index)
            layout.addWidget(button)
        self._group.idClicked.connect(self.changed.emit)
        self.setStyleSheet(
            "QPushButton[role='segment'] { border-radius: 0; border-right-width: 0; }"
            "QPushButton[role='segment']:first { border-top-left-radius: 8px; }"
        )

    def current(self) -> int:
        return self._group.checkedId()


class Tabs(QTabWidget):
    def __init__(self, labels: list[str] | None = None, parent=None) -> None:
        super().__init__(parent)
        if labels:
            for label in labels:
                self.addTab(QWidget(), label)


class Banner(QFrame):
    def __init__(self, text: str, level: str = "info", parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Banner")
        self.setProperty("level", level)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        self.label = QLabel(text)
        self.label.setWordWrap(True)
        layout.addWidget(self.label)

    def set_text(self, text: str) -> None:
        self.label.setText(text)


class Dialog(QDialog):
    def __init__(self, title: str, body: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(420)
        self.setStyleSheet("QDialog { background: %s; }" % TOKENS["light"]["bg"])
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        heading = QLabel(title)
        heading.setProperty("subheading", True)
        layout.addWidget(heading)
        if body:
            text = QLabel(body)
            text.setWordWrap(True)
            text.setProperty("muted", True)
            text.setAlignment(Qt.AlignmentFlag.AlignTop)
            layout.addWidget(text, 0)
        self.content = QVBoxLayout()
        layout.addLayout(self.content)
        layout.addStretch(1)
        self.buttons = QHBoxLayout()
        self.buttons.addStretch(1)
        layout.addLayout(self.buttons)

    def add_button(self, text: str, role: str = "secondary") -> Button:
        button = Button(text, role)
        self.buttons.addWidget(button)
        return button


class Progress(QProgressBar):
    def __init__(self, value: int = 0, parent=None) -> None:
        super().__init__(parent)
        self.setRange(0, 100)
        self.setValue(value)
        self.setTextVisible(False)
        self.setFixedHeight(8)


class Slider(QSlider):
    def __init__(self, parent=None) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setMinimumHeight(CONTROL["height"])


class List(QListWidget):
    def __init__(self, items: list[str] | None = None, parent=None) -> None:
        super().__init__(parent)
        if items:
            self.addItems(items)
        self.setMinimumHeight(120)