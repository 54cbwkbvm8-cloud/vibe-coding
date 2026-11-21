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
    QScrollBar,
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

from .icons import paint_icon
from .mode import widget_mode
from .radius import BASE_RADIUS, radius_for_height, radius_for_size
from .theme import CONTROL, LAYOUT, SHADOW, TOKENS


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
        mode = widget_mode(self)
        colors = TOKENS[mode]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        checked = self.isCheckable() and self.isChecked()
        surface = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if checked:
            painter.setBrush(QColor(colors["accent"]))
            painter.setPen(QPen(QColor(colors["accent"]), 1))
        elif self.isDown():
            painter.setBrush(QColor(colors["pressed"]))
            painter.setPen(QPen(QColor(colors["borderStrong"]), 1))
        elif self.underMouse():
            painter.setBrush(QColor(colors["hover"]))
            painter.setPen(QPen(QColor(colors["borderStrong"]), 1))
        else:
            painter.setBrush(QColor(colors["surfaceAlt"]))
            painter.setPen(QPen(QColor(colors["borderStrong"]), 1))
        painter.drawRoundedRect(surface, BASE_RADIUS, BASE_RADIUS)
        paint_icon(painter, self.kind, QRectF(6, 6, self.width() - 12, self.height() - 12),
                   QColor(colors["accentText"] if checked else colors["text"]), 1.5)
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
        mode = widget_mode(self)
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


class SwitchRow(QWidget):
    """Label + switch row used for every boolean setting."""

    toggled = Signal(bool)

    def __init__(self, text: str, checked: bool = False, parent=None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        self.label = QLabel(text)
        self.label.setObjectName("rowTitle")
        self.switch = Switch(checked)
        self.switch.toggled.connect(self.toggled.emit)
        layout.addWidget(self.label, 1)
        layout.addWidget(self.switch, 0, Qt.AlignmentFlag.AlignRight)
        self.setMinimumHeight(CONTROL["height"])

    def isChecked(self) -> bool:
        return self.switch.isChecked()

    def setChecked(self, checked: bool) -> None:
        self.switch.setChecked(checked)

    def blockSignals(self, block: bool) -> bool:
        self.switch.blockSignals(block)
        return super().blockSignals(block)

    def setToolTip(self, text: str) -> None:
        self.switch.setToolTip(text)
        super().setToolTip(text)

    def setEnabled(self, enabled: bool) -> None:
        super().setEnabled(enabled)
        self.switch.setEnabled(enabled)
        self.label.setEnabled(enabled)


class Select(QComboBox):
    def __init__(self, items: list[str] | None = None, parent=None) -> None:
        super().__init__(parent)
        if items:
            self.addItems(items)
        self.setMinimumHeight(CONTROL["height"])


class SegmentButton(QAbstractButton):
    """Text-only child of Segmented; the parent paints the track."""

    def __init__(self, text: str, parent=None) -> None:
        super().__init__(parent)
        self.setText(text)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumHeight(CONTROL["height"])

    def paintEvent(self, _event) -> None:
        mode = widget_mode(self)
        colors = TOKENS[mode]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        checked = self.isChecked()
        painter.setPen(QColor(colors["accentText"] if checked else colors["text"]))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.text())
        if self.hasFocus():
            radius = max(0, BASE_RADIUS - 3)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(colors["focus"]), 2))
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(2, 2, -2, -2),
                                    radius, radius)
        painter.end()


class Segmented(QWidget):
    """Rounded track with a rounded selected slider and no inner dividers."""

    changed = Signal(int)

    def __init__(self, labels: list[str], parent=None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(CONTROL["height"] + 6)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(2)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: list[SegmentButton] = []
        for index, text in enumerate(labels):
            button = SegmentButton(text, self)
            self._group.addButton(button, index)
            self._buttons.append(button)
            layout.addWidget(button, 1)
            button.toggled.connect(self.update)
        if self._buttons:
            self._buttons[0].setChecked(True)
        self._group.idClicked.connect(self.changed.emit)

    def current(self) -> int:
        return self._group.checkedId()

    def paintEvent(self, _event) -> None:
        mode = widget_mode(self)
        colors = TOKENS[mode]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        track = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        painter.setPen(QPen(QColor(colors["borderStrong"]), 1))
        painter.setBrush(QColor(colors["surfaceAlt"]))
        painter.drawRoundedRect(track, BASE_RADIUS, BASE_RADIUS)
        checked = self._group.checkedButton()
        if checked is not None:
            area = QRectF(checked.geometry()).adjusted(0.5, 0.5, -0.5, -0.5)
            painter.setPen(QPen(QColor(colors["accent"]), 1))
            painter.setBrush(QColor(colors["accent"]))
            inner_radius = max(0, BASE_RADIUS - 3)
            painter.drawRoundedRect(area, inner_radius, inner_radius)
        painter.end()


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
        self._level = level
        layout = QHBoxLayout(self)
        layout.setContentsMargins(46, 12, 16, 12)
        self.label = QLabel(text)
        self.label.setWordWrap(True)
        layout.addWidget(self.label)

    @classmethod
    def wrap(cls, label: QLabel, level: str = "info",
             well: bool = False) -> "Banner":
        frame = cls("", level, label.parentWidget())
        frame.setProperty("well", well)
        frame.layout().removeWidget(frame.label)
        frame.label.deleteLater()
        frame.label = label
        frame.label.setParent(frame)
        frame.layout().addWidget(frame.label)
        return frame

    def set_text(self, text: str) -> None:
        self.label.setText(text)
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        colors = TOKENS[widget_mode(self)]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint_icon(
            painter,
            "error" if self._level == "error" else "info",
            QRectF(16, (self.height() - 20) / 2, 20, 20),
            QColor(colors["text"]),
            1.5,
        )
        painter.end()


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
        mode = widget_mode(self)
        colors = TOKENS[mode]
        rect = QRectF(handle).adjusted(-2, -2, 2, 2)
        radius = radius_for_size(rect.width(), rect.height())
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(colors["focus"]), 2))
        painter.drawRoundedRect(rect, radius, radius)
        painter.end()


class RoundedScrollBar(QScrollBar):
    """Scrollbar whose handle keeps the design radius instead of a square bar."""

    def __init__(self, orientation=Qt.Orientation.Vertical, parent=None) -> None:
        super().__init__(orientation, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if orientation == Qt.Orientation.Vertical:
            self.setFixedWidth(10)
        else:
            self.setFixedHeight(10)

    def paintEvent(self, _event) -> None:
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        handle = self.style().subControlRect(
            QStyle.ComplexControl.CC_ScrollBar,
            option,
            QStyle.SubControl.SC_ScrollBarSlider,
            self,
        )
        if not handle.isValid():
            return
        colors = TOKENS[widget_mode(self)]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.orientation() == Qt.Orientation.Vertical:
            rect = QRectF(0, handle.top(), self.width(), handle.height())
            rect = rect.adjusted(0, 1, 0, -1)
        else:
            rect = QRectF(handle.left(), 0, handle.width(), self.height())
            rect = rect.adjusted(1, 0, -1, 0)
        radius = radius_for_size(rect.width(), rect.height())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colors["borderStrong"]))
        painter.drawRoundedRect(rect, radius, radius)
        painter.end()


class RoundedItemDelegate(QStyledItemDelegate):
    """List rows painted as rounded surfaces.

    Qt's native item selection ignores QSS border-radius, which left the black
    selected row with square corners. Painting the row ourselves is the only
    reliable way to keep every selectable item on the same radius token.
    """

    def __init__(self, parent=None, icons: list[str] | None = None) -> None:
        super().__init__(parent)
        self._icons = icons or []

    def sizeHint(self, option: QStyleOptionViewItem, index) -> QSize:
        size = super().sizeHint(option, index)
        size.setHeight(max(size.height(), LAYOUT["rowMinHeight"]))
        return size

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:
        widget = option.widget
        mode = widget_mode(widget) if widget is not None else "light"
        colors = TOKENS[mode]
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        surface = QRectF(option.rect.adjusted(1, 1, -1, -1))
        surface_radius = radius_for_size(surface.width(), surface.height())
        enabled = bool(option.state & QStyle.StateFlag.State_Enabled)
        if selected:
            fill = QColor(colors["accent"])
            border = QColor(colors["accent"])
            text_color = QColor(colors["accentText"])
        elif hovered:
            fill = QColor(colors["hover"])
            border = QColor(colors["borderStrong"])
            text_color = QColor(colors["text"])
        else:
            fill = QColor(colors["surfaceAlt"])
            border = QColor(colors["borderStrong"])
            text_color = QColor(colors["text"])
        if not enabled:
            fill = QColor(colors["surface"])
            border = QColor(colors["borderSubtle"])
            text_color = QColor(colors["textDisabled"])
        painter.setPen(QPen(border, 1))
        painter.setBrush(fill)
        painter.drawRoundedRect(surface, surface_radius, surface_radius)

        icon_kind = self._icons[index.row()] if index.row() < len(self._icons) else ""
        left = 12
        if icon_kind:
            paint_icon(painter, icon_kind,
                       QRectF(surface.left() + 12,
                              surface.center().y() - 9, 18, 18),
                       text_color, 1.5)
            left = 40
        text = option.fontMetrics.elidedText(
            index.data(Qt.ItemDataRole.DisplayRole) or "",
            Qt.TextElideMode.ElideRight,
            int(surface.width()) - left - 10,
        )
        painter.setPen(text_color)
        painter.setFont(option.font)
        painter.drawText(surface.adjusted(left, 0, -10, 0),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)

        if option.state & QStyle.StateFlag.State_HasFocus:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(colors["focus"]), 2))
            painter.drawRoundedRect(surface.adjusted(1, 1, -1, -1), surface_radius, surface_radius)
        painter.restore()


class List(QListWidget):
    def __init__(self, items: list[str] | None = None, parent=None,
                 icons: list[str] | None = None) -> None:
        super().__init__(parent)
        if items:
            self.addItems(items)
        self.setMinimumHeight(120)
        self.setSpacing(LAYOUT["navItemGap"])
        self.setVerticalScrollBar(RoundedScrollBar(Qt.Orientation.Vertical, self))
        self.setItemDelegate(RoundedItemDelegate(self, icons))