"""Reusable black-and-white components for the redesign."""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPalette, QPen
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
    QStyle,
    QStyledItemDelegate,
    QStyleOptionSlider,
    QStyleOptionViewItem,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .radius import BASE_RADIUS, radius_for_height, radius_for_size
from .theme import CONTROL, TOKENS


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
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(colors["surfaceAlt"]))
            painter.drawRoundedRect(QRectF(self.rect()), BASE_RADIUS, BASE_RADIUS)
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
            rect = QRectF(self.rect().adjusted(1, 1, -2, -2))
            painter.drawRoundedRect(rect, BASE_RADIUS, BASE_RADIUS)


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
        track_radius = radius_for_height(track.height())
        painter.drawRoundedRect(track, track_radius, track_radius)
        handle = self.height() - 8
        x = self.width() - handle - 4 if self.isChecked() else 4
        painter.setBrush(QColor(colors["accentText"] if self.isChecked() else colors["text"]))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(x, 5, handle, handle))
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(colors["focus"]), 2))
            focus_radius = radius_for_height(self.height())
            rect = QRectF(0, 0, self.width() - 1, self.height() - 1)
            painter.drawRoundedRect(rect, focus_radius, focus_radius)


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
            if len(labels) == 1:
                position = "only"
            elif index == 0:
                position = "first"
            elif index == len(labels) - 1:
                position = "last"
            else:
                position = "middle"
            button.setProperty("segmentPos", position)
            button.setMinimumHeight(CONTROL["height"])
            if index == 0:
                button.setChecked(True)
            self._group.addButton(button, index)
            layout.addWidget(button)
        self._group.idClicked.connect(self.changed.emit)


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
        self.setObjectName("Root")
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(420)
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

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if not self.hasFocus():
            return
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        handle = self.style().subControlRect(
            QStyle.ComplexControl.CC_Slider, option,
            QStyle.SubControl.SC_SliderHandle, self)
        mode = "dark" if self.palette().color(QPalette.ColorRole.Base).lightness() < 128 else "light"
        colors = TOKENS[mode]
        rect = QRectF(handle).adjusted(-2, -2, 2, 2)
        radius = radius_for_size(rect.width(), rect.height())
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(colors["focus"]), 2))
        painter.drawRoundedRect(rect, radius, radius)
        painter.end()


class RoundedItemDelegate(QStyledItemDelegate):
    """List rows painted as rounded surfaces.

    Qt's native item selection ignores QSS border-radius, which left the black
    selected row with square corners. Painting the row ourselves is the only
    reliable way to keep every selectable item on the same radius token.
    """

    def sizeHint(self, option: QStyleOptionViewItem, index) -> QSize:
        size = super().sizeHint(option, index)
        size.setHeight(max(size.height(), CONTROL["minTarget"]))
        return size

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:
        widget = option.widget
        palette = widget.palette() if widget is not None else option.palette
        base_color = palette.color(QPalette.ColorRole.Base)
        mode = "dark" if base_color.lightness() < 128 else "light"
        colors = TOKENS[mode]
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        surface = QRectF(option.rect.adjusted(2, 1, -2, -1))
        surface_radius = radius_for_size(surface.width(), surface.height())
        painter.setPen(Qt.PenStyle.NoPen)
        if selected:
            painter.setBrush(QColor(colors["accent"]))
            painter.drawRoundedRect(surface, surface_radius, surface_radius)
        elif hovered:
            painter.setBrush(QColor(colors["surfaceAlt"]))
            painter.drawRoundedRect(surface, surface_radius, surface_radius)

        text = option.fontMetrics.elidedText(
            index.data(Qt.ItemDataRole.DisplayRole) or "",
            Qt.TextElideMode.ElideRight,
            int(surface.width()) - 16,
        )
        painter.setPen(QColor(colors["accentText"] if selected else colors["text"]))
        painter.setFont(option.font)
        painter.drawText(surface.adjusted(8, 0, -8, 0),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)

        if option.state & QStyle.StateFlag.State_HasFocus:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(colors["focus"]), 2))
            painter.drawRoundedRect(surface.adjusted(1, 1, -1, -1), surface_radius, surface_radius)
        painter.restore()


class List(QListWidget):
    def __init__(self, items: list[str] | None = None, parent=None) -> None:
        super().__init__(parent)
        if items:
            self.addItems(items)
        self.setMinimumHeight(120)
        self.setItemDelegate(RoundedItemDelegate(self))