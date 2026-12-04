"""Reusable black-and-white components for the redesign."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPalette, QPen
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
    QScrollArea,
    QScrollBar,
    QSizePolicy,
    QSlider,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionSlider,
    QStyleOptionProgressBar,
    QStylePainter,
    QStyleOptionViewItem,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .icons import paint_icon
from .motion import MotionService
from .flat import paint_flat_surface
from .scrim import ModalScrim
from .inputs import AnimatedLineEdit, AnimatedPlainTextEdit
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


def _blend(base: QColor, target: QColor, t: float) -> QColor:
    t = max(0.0, min(1.0, t))
    return QColor(
        round(base.red() + (target.red() - base.red()) * t),
        round(base.green() + (target.green() - base.green()) * t),
        round(base.blue() + (target.blue() - base.blue()) * t),
    )


class AnimatedButton(QPushButton):
    """Custom-painted button with soft gray states and a 0.98 press scale."""

    def __init__(self, text: str = "", role: str = "secondary", parent=None) -> None:
        super().__init__(text, parent)
        self._role = role
        self.setProperty("role", role)
        self._hover_t = 0.0
        self._press_t = 0.0
        self._focus_t = 0.0
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(CONTROL["minTarget"], CONTROL["minTarget"])
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def set_role(self, role: str) -> None:
        self._role = role
        self.setProperty("role", role)
        self.update()

    def enterEvent(self, event) -> None:
        MotionService.instance().animate(
            f"btn-hover-{id(self)}", 1.0, self._set_hover,
            duration_key="fast", easing="standard",
        )
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        MotionService.instance().animate(
            f"btn-hover-{id(self)}", 0.0, self._set_hover,
            duration_key="fast", easing="standard",
        )
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            MotionService.instance().animate(
                f"btn-press-{id(self)}", 1.0, self._set_press,
                duration_key="fast", easing="enter",
            )
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        MotionService.instance().animate(
            f"btn-press-{id(self)}", 0.0, self._set_press,
            duration_key="fast", easing="exit",
        )
        super().mouseReleaseEvent(event)

    def focusInEvent(self, event) -> None:
        keyboard = event.reason() in (
            Qt.FocusReason.TabFocusReason,
            Qt.FocusReason.BacktabFocusReason,
            Qt.FocusReason.ShortcutFocusReason,
        )
        self._keyboard_focus = keyboard
        MotionService.instance().animate(
            f"btn-focus-{id(self)}", 1.0 if keyboard else 0.0,
            self._set_focus, duration_key="fast", easing="standard",
        )
        super().focusInEvent(event)

    def focusOutEvent(self, event) -> None:
        MotionService.instance().animate(
            f"btn-focus-{id(self)}", 0.0, self._set_focus,
            duration_key="fast", easing="standard",
        )
        super().focusOutEvent(event)

    def _set_hover(self, value: float) -> None:
        self._hover_t = value
        self.update()

    def _set_press(self, value: float) -> None:
        self._press_t = value
        self.update()

    def _set_focus(self, value: float) -> None:
        self._focus_t = value
        self.update()

    def paintEvent(self, _event) -> None:
        colors = TOKENS[widget_mode(self)]
        primary = self._role == "primary" or self.objectName() == "sendButton"
        danger = self._role == "danger"
        checked = self.isCheckable() and self.isChecked()
        if not self.isEnabled():
            fill = QColor(colors["controlDisabled"])
            border = QColor(colors["borderSubtle"])
            ink = QColor(colors["textDisabled"])
        elif primary:
            fill = _blend(QColor(colors["accentStrong"]),
                          QColor(colors["accentStrongHover"]), self._hover_t)
            fill = _blend(fill, QColor(colors["accentStrongPressed"]),
                          self._press_t)
            border = QColor(fill)
            ink = QColor(colors["accentText"])
        elif checked:
            fill = _blend(QColor(colors["accent"]),
                          QColor(colors["accentHover"]), self._hover_t)
            fill = _blend(fill, QColor(colors["accentPressed"]),
                          self._press_t)
            border = QColor(fill)
            ink = QColor(colors["accentText"])
        elif danger:
            fill = QColor(colors["danger"])
            border = QColor(colors["danger"])
            ink = QColor(colors["dangerText"])
        else:
            base = QColor(colors["control"])
            hover = QColor(colors["controlHover"])
            pressed = QColor(colors["controlPressed"])
            fill = QColor(base)
            if self._hover_t > 0:
                fill.setRgbF(
                    fill.redF() + (hover.redF() - fill.redF()) * self._hover_t,
                    fill.greenF() + (hover.greenF() - fill.greenF()) * self._hover_t,
                    fill.blueF() + (hover.blueF() - fill.blueF()) * self._hover_t,
                    fill.alphaF(),
                )
            if self._press_t > 0:
                fill.setRgbF(
                    fill.redF() + (pressed.redF() - fill.redF()) * self._press_t,
                    fill.greenF() + (pressed.greenF() - fill.greenF()) * self._press_t,
                    fill.blueF() + (pressed.blueF() - fill.blueF()) * self._press_t,
                    fill.alphaF(),
                )
            border = QColor(colors["controlBorderHover"] if self._hover_t > 0.2
                            else colors["controlBorder"])
            ink = QColor(colors["text"])
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        scale = 1.0 - 0.02 * self._press_t
        if scale < 0.999:
            painter.translate(self.width() / 2, self.height() / 2)
            painter.scale(scale, scale)
            painter.translate(-self.width() / 2, -self.height() / 2)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = radius_for_size(rect.width(), rect.height())
        painter.setPen(QPen(border, 1))
        painter.setBrush(fill)
        painter.drawRoundedRect(rect, radius, radius)
        font = QFont(self.font())
        font.setPixelSize(14)
        painter.setFont(font)
        painter.setPen(ink)
        painter.drawText(rect.adjusted(12, 0, -12, 0),
                         Qt.AlignmentFlag.AlignCenter, self.text())
        if self._focus_t > 0.0:
            focus = QColor(colors["accentText"] if (primary or checked)
                           else colors["focus"])
            focus.setAlphaF(self._focus_t)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(focus, 2))
            painter.drawRoundedRect(rect.adjusted(1, 1, -2, -2),
                                    max(0, radius - 1), max(0, radius - 1))
        painter.end()


class Button(AnimatedButton):
    def __init__(self, text: str, role: str = "secondary", parent=None) -> None:
        super().__init__(text, role, parent)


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
        self._hover_t = 0.0
        self._focus_t = 0.0

    def enterEvent(self, event) -> None:
        MotionService.instance().animate(
            f"icon-hover-{id(self)}", 1.0, self._set_hover,
            duration_key="fast", easing="standard",
        )
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        MotionService.instance().animate(
            f"icon-hover-{id(self)}", 0.0, self._set_hover,
            duration_key="fast", easing="standard",
        )
        super().leaveEvent(event)

    def focusInEvent(self, event) -> None:
        keyboard = event.reason() in (
            Qt.FocusReason.TabFocusReason,
            Qt.FocusReason.BacktabFocusReason,
            Qt.FocusReason.ShortcutFocusReason,
        )
        MotionService.instance().animate(
            f"icon-focus-{id(self)}", 1.0 if keyboard else 0.0,
            self._set_focus, duration_key="fast", easing="standard",
        )
        super().focusInEvent(event)

    def focusOutEvent(self, event) -> None:
        MotionService.instance().animate(
            f"icon-focus-{id(self)}", 0.0, self._set_focus,
            duration_key="fast", easing="standard",
        )
        super().focusOutEvent(event)

    def _set_hover(self, value: float) -> None:
        self._hover_t = value
        self.update()

    def _set_focus(self, value: float) -> None:
        self._focus_t = value
        self.update()

    def paintEvent(self, _event) -> None:
        mode = widget_mode(self)
        colors = TOKENS[mode]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        checked = self.isCheckable() and self.isChecked()
        surface = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if not self.isEnabled():
            painter.setBrush(QColor(colors["controlDisabled"]))
            painter.setPen(QPen(QColor(colors["borderSubtle"]), 1))
            ink = QColor(colors["textDisabled"])
        elif checked:
            painter.setBrush(QColor(colors["accentStrong"]))
            painter.setPen(QPen(QColor(colors["accentStrong"]), 1))
            ink = QColor(colors["accentText"])
        elif self.isDown():
            painter.setBrush(QColor(colors["controlPressed"]))
            painter.setPen(QPen(QColor(colors["controlBorder"]), 1))
            ink = QColor(colors["text"])
        elif self._hover_t > 0.0:
            base = QColor(colors["control"])
            hover = QColor(colors["controlHover"])
            base.setRedF(base.redF() + (hover.redF() - base.redF()) * self._hover_t)
            base.setGreenF(base.greenF() + (hover.greenF() - base.greenF()) * self._hover_t)
            base.setBlueF(base.blueF() + (hover.blueF() - base.blueF()) * self._hover_t)
            painter.setBrush(base)
            painter.setPen(QPen(QColor(colors["controlBorder"]), 1))
            ink = QColor(colors["text"])
        else:
            painter.setBrush(QColor(colors["control"]))
            painter.setPen(QPen(QColor(colors["controlBorder"]), 1))
            ink = QColor(colors["text"])
        painter.drawRoundedRect(surface, BASE_RADIUS, BASE_RADIUS)
        paint_icon(painter, self.kind, QRectF(6, 6, self.width() - 12, self.height() - 12),
                   ink, 1.5)
        if self._focus_t > 0.0:
            focus = QColor(colors["accentText"] if checked else colors["focus"])
            focus.setAlphaF(self._focus_t)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(focus, 2))
            rect = QRectF(self.rect().adjusted(1, 1, -2, -2))
            painter.drawRoundedRect(rect, BASE_RADIUS, BASE_RADIUS)


class TextInput(AnimatedLineEdit):
    def __init__(self, placeholder: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setMinimumHeight(CONTROL["height"])


class TextArea(AnimatedPlainTextEdit):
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
        self._thumb_t = 1.0 if checked else 0.0
        self._hover_t = 0.0
        self._keyboard_focus = False
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.toggled.connect(self._animate_thumb)

    def enterEvent(self, event) -> None:
        MotionService.instance().animate(
            f"switch-hover-{id(self)}", 1.0, self._set_hover,
            duration_key="fast", easing="standard",
        )
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        MotionService.instance().animate(
            f"switch-hover-{id(self)}", 0.0, self._set_hover,
            duration_key="fast", easing="standard",
        )
        super().leaveEvent(event)

    def _set_hover(self, value: float) -> None:
        self._hover_t = value
        self.update()

    def focusInEvent(self, event) -> None:
        self._keyboard_focus = event.reason() in (
            Qt.FocusReason.TabFocusReason,
            Qt.FocusReason.BacktabFocusReason,
            Qt.FocusReason.ShortcutFocusReason,
        )
        super().focusInEvent(event)

    def focusOutEvent(self, event) -> None:
        self._keyboard_focus = False
        super().focusOutEvent(event)

    def _animate_thumb(self, checked: bool) -> None:
        MotionService.instance().animate(
            f"switch-{id(self)}", 1.0 if checked else 0.0,
            self._set_thumb, duration_key="fast", easing="standard",
        )

    def _set_thumb(self, value: float) -> None:
        self._thumb_t = value
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(44, 32)

    def paintEvent(self, _event) -> None:
        mode = widget_mode(self)
        colors = TOKENS[mode]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        track = QRectF(2, 4, self.width() - 4, self.height() - 8)
        if not self.isEnabled():
            fill = QColor(colors["controlDisabled"])
            border = QColor(colors["borderSubtle"])
        elif self.isChecked():
            fill = _blend(QColor(colors["accentStrong"]),
                          QColor(colors["accentHover"]), self._hover_t)
            border = _blend(QColor(colors["accentStrong"]),
                            QColor(colors["accentHover"]), self._hover_t)
        else:
            fill = _blend(QColor(colors["control"]),
                          QColor(colors["controlHover"]), self._hover_t)
            border = _blend(QColor(colors["controlBorder"]),
                            QColor(colors["controlBorderHover"]), self._hover_t)
        painter.setBrush(fill)
        painter.setPen(QPen(border, 1))
        track_radius = radius_for_height(track.height())
        painter.drawRoundedRect(track, track_radius, track_radius)
        handle = self.height() - 8
        x = 4 + (self.width() - handle - 8) * self._thumb_t
        painter.setBrush(QColor(
            colors["controlBorder"] if not self.isEnabled() else colors["switchThumb"]))
        painter.setPen(QPen(QColor(
            colors["borderSubtle"] if not self.isEnabled() else colors["controlBorder"]), 1))
        painter.drawEllipse(QRectF(x + 1, 6, handle - 2, handle - 2))
        if self._thumb_t > 0.5:
            check_color = QColor(colors["textDisabled"] if not self.isEnabled()
                                 else colors["accentText"])
            painter.setPen(QPen(check_color, 1.8, Qt.PenStyle.SolidLine,
                                Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            cy = track.center().y()
            painter.drawPolyline([
                QPointF(9, cy),
                QPointF(12, cy + 3),
                QPointF(17, cy - 4),
            ])
        if self._keyboard_focus and self.hasFocus():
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

    def focusInEvent(self, event) -> None:
        self._keyboard_focus = event.reason() in (
            Qt.FocusReason.TabFocusReason,
            Qt.FocusReason.BacktabFocusReason,
            Qt.FocusReason.ShortcutFocusReason,
        )
        super().focusInEvent(event)

    def paintEvent(self, _event) -> None:
        mode = widget_mode(self)
        colors = TOKENS[mode]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if getattr(self, "_keyboard_focus", False) and self.hasFocus():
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
        self.setFixedHeight(36)
        self.setSizePolicy(QSizePolicy.Policy.Preferred,
                           QSizePolicy.Policy.Fixed)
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
        self._indicator = 0.0
        self._hover_t = 0.0
        self._press_t = 0.0
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        for index, button in enumerate(self._buttons):
            button.toggled.connect(
                lambda checked, i=index: self._animate_to(i) if checked else None
            )
            button.pressed.connect(lambda: self._set_pressed(1.0))
            button.released.connect(lambda: self._set_pressed(0.0))
        self._group.idClicked.connect(self._animate_to)
        self._group.idClicked.connect(self.changed.emit)

    def _animate_to(self, index: int) -> None:
        MotionService.instance().animate_value(
            f"segment-{id(self)}", self._indicator, float(index),
            self._set_indicator, duration_key="base", easing="standard",
        )

    def _set_indicator(self, value: float) -> None:
        self._indicator = value
        self.update()

    def _set_hover(self, value: float) -> None:
        self._hover_t = value
        self.update()

    def _set_pressed(self, value: float) -> None:
        MotionService.instance().animate(
            f"segment-press-{id(self)}", value, self._apply_pressed,
            duration_key="fast", easing="standard",
        )

    def _apply_pressed(self, value: float) -> None:
        self._press_t = value
        self.update()

    def enterEvent(self, event) -> None:
        MotionService.instance().animate(
            f"segment-hover-{id(self)}", 1.0, self._set_hover,
            duration_key="fast", easing="standard",
        )
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        MotionService.instance().animate(
            f"segment-hover-{id(self)}", 0.0, self._set_hover,
            duration_key="fast", easing="standard",
        )
        super().leaveEvent(event)

    def current(self) -> int:
        return self._group.checkedId()

    def paintEvent(self, _event) -> None:
        mode = widget_mode(self)
        colors = TOKENS[mode]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        track = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        enabled = self.isEnabled()
        if enabled:
            fill = _blend(QColor(colors["control"]),
                          QColor(colors["controlHover"]), self._hover_t)
            fill = _blend(fill, QColor(colors["controlPressed"]), self._press_t)
            border = _blend(QColor(colors["controlBorder"]),
                            QColor(colors["controlBorderHover"]),
                            max(self._hover_t, self._press_t))
        else:
            fill = QColor(colors["controlDisabled"])
            border = QColor(colors["borderSubtle"])
        painter.setPen(QPen(border, 1))
        painter.setBrush(fill)
        painter.drawRoundedRect(track, BASE_RADIUS, BASE_RADIUS)
        if self._buttons:
            low = max(0, min(len(self._buttons) - 1, int(self._indicator)))
            high = min(len(self._buttons) - 1, low + 1)
            fraction = self._indicator - low
            a = QRectF(self._buttons[low].geometry())
            b = QRectF(self._buttons[high].geometry())
            left = a.left() + (b.left() - a.left()) * fraction
            width = a.width() + (b.width() - a.width()) * fraction
            area = QRectF(left, a.top(), width, a.height()).adjusted(
                0.5, 0.5, -0.5, -0.5
            )
            painter.setPen(QPen(QColor(
                colors["controlBorderHover"] if enabled else colors["borderSubtle"]), 1))
            painter.setBrush(QColor(
                colors["segmentSelected"] if enabled else colors["controlDisabled"]))
            inner_radius = max(0, BASE_RADIUS - 3)
            painter.drawRoundedRect(area, inner_radius, inner_radius)
            from PySide6.QtGui import QFont
            font = QFont(self.font())
            font.setPixelSize(14)
            painter.setFont(font)
            for index, button in enumerate(self._buttons):
                near = abs(self._indicator - index) <= 0.6
                if not enabled:
                    painter.setPen(QColor(colors["textDisabled"]))
                else:
                    painter.setPen(QColor(colors["text"] if near
                                          else colors["textMuted"]))
                painter.drawText(button.geometry(),
                                 Qt.AlignmentFlag.AlignCenter, button.text())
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
        self.setObjectName("AppDialog")
        self.setWindowTitle(title)
        self.setModal(True)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMinimumWidth(480)
        self.setMaximumWidth(640)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        heading = QLabel(title)
        heading.setObjectName("dialogTitle")
        heading.setProperty("subheading", True)
        layout.addWidget(heading)
        if body:
            text = QLabel(body)
            text.setObjectName("dialogBody")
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

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        paint_flat_surface(self, painter, fill_key="surface")
        painter.end()

    def exec(self) -> int:
        parent = self.parentWidget()
        scrim = None
        if parent is not None:
            scrim = ModalScrim(parent)
            scrim.show_fade()
        try:
            return super().exec()
        finally:
            if scrim is not None:
                scrim.hide()
                scrim.deleteLater()

    def add_button(self, text: str, role: str = "secondary") -> Button:
        button = Button(text, role)
        self.buttons.addWidget(button)
        return button

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._dialog_base = self.geometry()

        def apply(value: float) -> None:
            self.setWindowOpacity(value)
            base = self._dialog_base
            scale = 0.96 + 0.04 * value
            width = round(base.width() * scale)
            height = round(base.height() * scale)
            self.setGeometry(
                base.center().x() - width // 2,
                base.center().y() - height // 2,
                width, height,
            )

        if MotionService.instance().multiplier > 0:
            apply(0.0)
            MotionService.instance().animate(
                f"dialog-{id(self)}", 1.0, apply,
                duration_key="base", easing="enter", start=0.0,
                done=lambda: self.setGeometry(self._dialog_base),
            )
        else:
            self.setWindowOpacity(1.0)
            self.setGeometry(self._dialog_base)


class _DisplayValueMotion:
    def _init_display_value(self) -> None:
        self._display_value = float(self.value())
        self._target_value = self.value()
        self.valueChanged.connect(self._animate_display_value)

    def _animate_display_value(self, value: int) -> None:
        self._target_value = value
        key = f"display-value-{id(self)}"
        service = MotionService.instance()
        if not self.isVisible() or self._tracks_pointer():
            service.stop(key)
            self._set_display_value(float(value))
            return
        service.animate_value(
            key, self._display_value, float(value), self._set_display_value,
            duration_key="fast", easing="standard",
        )

    def _tracks_pointer(self) -> bool:
        return False

    def _set_display_value(self, value: float) -> None:
        self._display_value = value
        self.update()

    def _value_for_paint(self, actual: int) -> int:
        if self._target_value != self.value() or self._tracks_pointer():
            return actual
        return max(self.minimum(), min(self.maximum(), round(self._display_value)))

    def hideEvent(self, event) -> None:
        MotionService.instance().stop(f"display-value-{id(self)}")
        self._set_display_value(float(self.value()))
        super().hideEvent(event)


class Progress(_DisplayValueMotion, QProgressBar):
    def __init__(self, value: int = 0, parent=None) -> None:
        super().__init__(parent)
        self.setRange(0, 100)
        self.setValue(value)
        self.setTextVisible(False)
        self.setFixedHeight(8)
        self._init_display_value()

    def paintEvent(self, event) -> None:
        option = QStyleOptionProgressBar()
        self.initStyleOption(option)
        if option.minimum != option.maximum:
            option.progress = self._value_for_paint(option.progress)
        painter = QStylePainter(self)
        painter.drawControl(QStyle.ControlElement.CE_ProgressBar, option)
        painter.end()


class Slider(_DisplayValueMotion, QSlider):
    def __init__(self, parent=None) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setMinimumHeight(CONTROL["height"])
        self._init_display_value()
        self.sliderPressed.connect(self._sync_drag_position)

    def _tracks_pointer(self) -> bool:
        return self.isSliderDown()

    def _sync_drag_position(self) -> None:
        MotionService.instance().stop(f"display-value-{id(self)}")
        self._set_display_value(float(self.sliderPosition()))

    def paintEvent(self, event) -> None:
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        option.subControls = QStyle.SubControl.SC_SliderGroove | QStyle.SubControl.SC_SliderHandle
        if self.tickPosition() != QSlider.TickPosition.NoTicks:
            option.subControls |= QStyle.SubControl.SC_SliderTickmarks
        option.sliderPosition = self._value_for_paint(option.sliderPosition)
        option.sliderValue = option.sliderPosition
        painter = QStylePainter(self)
        painter.drawComplexControl(QStyle.ComplexControl.CC_Slider, option)
        if self.hasFocus():
            handle = self.style().subControlRect(
                QStyle.ComplexControl.CC_Slider, option,
                QStyle.SubControl.SC_SliderHandle, self,
            )
            colors = TOKENS[widget_mode(self)]
            rect = QRectF(handle).adjusted(-2, -2, 2, 2)
            radius = radius_for_size(rect.width(), rect.height())
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(colors["focus"]), 2))
            painter.drawRoundedRect(rect, radius, radius)
        painter.end()


class SmoothScrollArea(QScrollArea):
    """Wheel scrolling eased for wheel devices, direct for precision devices."""

    def wheelEvent(self, event) -> None:
        pixel = event.pixelDelta().y()
        if pixel:
            super().wheelEvent(event)
            return
        delta = event.angleDelta().y()
        if not delta:
            super().wheelEvent(event)
            return
        bar = self.verticalScrollBar()
        target = bar.value() - delta / 120.0 * max(48, self.viewport().height() // 8)
        target = max(bar.minimum(), min(bar.maximum(), target))
        MotionService.instance().animate_value(
            f"scroll-{id(bar)}", bar.value(), target,
            lambda value: bar.setValue(int(round(value))),
            duration_key="fast", easing="standard",
        )
        event.accept()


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
        painter.setBrush(QColor(colors["controlBorder"]))
        painter.drawRoundedRect(rect, radius, radius)
        painter.end()


class RoundedItemDelegate(QStyledItemDelegate):
    """List rows painted as rounded surfaces.

    Qt's native item selection ignores QSS border-radius, which left the black
    selected row with square corners. Painting the row ourselves is the only
    reliable way to keep every selectable item on the same radius token.
    """

    def __init__(self, parent=None, icons: list[str] | None = None,
                 sliding: bool = False) -> None:
        super().__init__(parent)
        self._icons = icons or []
        self._sliding = sliding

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
        sliding_near = (
            self._sliding
            and widget is not None
            and hasattr(widget, "_indicator")
            and abs(widget._indicator - index.row()) < 0.75
        )
        if sliding_near:
            text_color = QColor(colors["accentText"])
            if hovered:
                painter.setPen(QPen(QColor(colors["controlBorder"]), 1))
                painter.setBrush(QColor(colors["controlHover"]))
                painter.drawRoundedRect(surface, surface_radius, surface_radius)
        elif selected and self._sliding:
            text_color = QColor(colors["text"])
        elif selected:
            fill = QColor(colors["accent"])
            border = QColor(colors["accent"])
            text_color = QColor(colors["accentText"])
        elif hovered:
            fill = QColor(colors["controlHover"])
            border = QColor(colors["controlBorder"])
            text_color = QColor(colors["text"])
        else:
            fill = QColor(colors["control"])
            border = QColor(colors["controlBorder"])
            text_color = QColor(colors["text"])
        if not enabled:
            fill = QColor(colors["surface"])
            border = QColor(colors["borderSubtle"])
            text_color = QColor(colors["textDisabled"])
        if not sliding_near and not (selected and self._sliding):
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

        if (option.state & QStyle.StateFlag.State_HasFocus
                and option.state & QStyle.StateFlag.State_KeyboardFocusChange):
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(
                colors["accentText"] if selected else colors["focus"]
            ), 2))
            painter.drawRoundedRect(surface.adjusted(1, 1, -1, -1), surface_radius, surface_radius)
        painter.restore()


class List(QListWidget):
    def __init__(self, items: list[str] | None = None, parent=None,
                 icons: list[str] | None = None, sliding: bool = False) -> None:
        super().__init__(parent)
        if items:
            self.addItems(items)
        self.setMinimumHeight(120)
        self.setSpacing(LAYOUT["navItemGap"])
        self.setVerticalScrollBar(RoundedScrollBar(Qt.Orientation.Vertical, self))
        self._sliding = sliding
        self._indicator = float(max(0, self.currentRow()))
        self.setItemDelegate(
            RoundedItemDelegate(self, icons, sliding=sliding)
        )
        if sliding:
            self.currentRowChanged.connect(self._slide_to)

    def _slide_to(self, row: int) -> None:
        if row < 0:
            return
        MotionService.instance().animate_value(
            f"list-indicator-{id(self)}", self._indicator, float(row),
            self._set_indicator, duration_key="base", easing="standard",
        )

    def _set_indicator(self, value: float) -> None:
        self._indicator = value
        self.viewport().update()

    @property
    def indicator_rect(self):
        return getattr(self, "_indicator_rect", None)

    def paintEvent(self, event) -> None:
        if self._sliding and self.count():
            low = max(0, min(self.count() - 1, int(self._indicator)))
            high = min(self.count() - 1, low + 1)
            fraction = self._indicator - low
            a = self.visualItemRect(self.item(low))
            b = self.visualItemRect(self.item(high))
            y = a.top() + (b.top() - a.top()) * fraction
            h = a.height() + (b.height() - a.height()) * fraction
            rect = QRectF(a.left() + 1, y + 1, a.width() - 2, h - 2)
            self._indicator_rect = rect
            painter = QPainter(self.viewport())
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(TOKENS[widget_mode(self)]["accent"]))
            radius = radius_for_size(rect.width(), rect.height())
            painter.drawRoundedRect(rect, radius, radius)
            painter.end()
        super().paintEvent(event)
