"""Input fields whose hover/focus chrome is tweened instead of QSS-switched.

QSS cannot interpolate colours between pseudo-states. These subclasses paint
the soft fill, 1 px outline and keyboard-only 2 px ring themselves, while Qt
still draws the text, selection, placeholder and combo arrow on top.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QLineEdit,
    QPlainTextEdit,
    QTextEdit,
)

from .motion import MotionService
from .radius import BASE_RADIUS
from .theme import TOKENS
from .mode import widget_mode

KEYBOARD = (
    Qt.FocusReason.TabFocusReason,
    Qt.FocusReason.BacktabFocusReason,
    Qt.FocusReason.ShortcutFocusReason,
)


def _mix(a: QColor, b: QColor, t: float) -> QColor:
    t = max(0.0, min(1.0, t))
    return QColor(
        round(a.red() + (b.red() - a.red()) * t),
        round(a.green() + (b.green() - a.green()) * t),
        round(a.blue() + (b.blue() - a.blue()) * t),
    )


def _radius(widget) -> float:
    return float(min(BASE_RADIUS, max(0, min(widget.width(), widget.height()) // 2)))


def paint_field_chrome(widget, state=None) -> None:
    """Draw the animated field surface; call before the base class paints."""

    state = state if state is not None else widget
    colors = TOKENS[widget_mode(state)]
    hover = getattr(state, "_hover_t", 0.0)
    focus = getattr(state, "_focus_t", 0.0)
    keyboard = bool(state.property("keyboardFocus"))
    if state.isEnabled():
        fill = _mix(QColor(colors["field"]), QColor(colors["fieldHover"]), hover)
        border = _mix(
            QColor(colors["controlBorder"]),
            QColor(colors["controlBorderHover"]),
            max(hover, focus, getattr(state, "_press_t", 0.0)),
        )
    else:
        fill = QColor(colors["controlDisabled"])
        border = QColor(colors["borderSubtle"])
    fill.setAlpha(255)
    painter = QPainter(widget)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    rect = QRectF(widget.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
    radius = _radius(widget)
    painter.setPen(QPen(border, 1))
    painter.setBrush(fill)
    painter.drawRoundedRect(rect, radius, radius)
    if keyboard and focus > 0.01:
        ring = QColor(colors["focus"])
        ring.setAlphaF(focus)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(ring, 2))
        painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius, radius)
    painter.end()


class _ChromeMixin:
    """Shared hover/focus tween state for the input subclasses."""

    def _chrome_init(self) -> None:
        self._hover_t = 0.0
        self._focus_t = 0.0
        self._press_t = 0.0
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        viewport = getattr(self, "viewport", None)
        if viewport is not None:
            viewport().installEventFilter(self)

    def _set_hover(self, value: float) -> None:
        self._hover_t = value
        self.update()

    def _set_focus(self, value: float) -> None:
        self._focus_t = value
        self.update()

    def _set_press(self, value: float) -> None:
        self._press_t = value
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            MotionService.instance().animate(
                f"field-press-{id(self)}", 1.0, self._set_press,
                duration_key="fast", easing="enter",
            )
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            MotionService.instance().animate(
                f"field-press-{id(self)}", 0.0, self._set_press,
                duration_key="fast", easing="exit",
            )
        super().mouseReleaseEvent(event)

    def _animate_hover(self, target: float) -> None:
        MotionService.instance().animate(
            f"field-hover-{id(self)}", target, self._set_hover,
            duration_key="fast", easing="standard",
        )

    def _animate_focus(self, target: float) -> None:
        MotionService.instance().animate(
            f"field-focus-{id(self)}", target, self._set_focus,
            duration_key="fast", easing="standard",
        )

    def enterEvent(self, event) -> None:
        self._animate_hover(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._animate_hover(0.0)
        super().leaveEvent(event)

    def focusInEvent(self, event) -> None:
        keyboard = event.reason() in KEYBOARD
        self.setProperty("keyboardFocus", keyboard)
        self._animate_focus(1.0)
        super().focusInEvent(event)

    def focusOutEvent(self, event) -> None:
        self._animate_focus(0.0)
        super().focusOutEvent(event)

    def eventFilter(self, watched, event) -> bool:
        viewport = getattr(self, "viewport", None)
        if viewport is not None and watched is viewport():
            if event.type() == QEvent.Type.Enter:
                self._animate_hover(1.0)
            elif event.type() == QEvent.Type.Leave:
                self._animate_hover(0.0)
            elif (event.type() == QEvent.Type.Paint
                  and getattr(self, "_chrome_viewport_paint", False)):
                # QAbstractScrollArea paints through its viewport; a painter
                # created on the frame itself fails during grab().
                paint_field_chrome(watched, self)
        return super().eventFilter(watched, event)

    def paintEvent(self, event) -> None:
        if not getattr(self, "_chrome_viewport_paint", False):
            paint_field_chrome(self)
        super().paintEvent(event)


class AnimatedLineEdit(_ChromeMixin, QLineEdit):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._chrome_init()


class AnimatedTextEdit(_ChromeMixin, QTextEdit):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._chrome_viewport_paint = True
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.document().setDocumentMargin(10)
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Base, QColor(0, 0, 0, 0))
        self.setPalette(palette)
        self._chrome_init()


class AnimatedPlainTextEdit(_ChromeMixin, QPlainTextEdit):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._chrome_viewport_paint = True
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.document().setDocumentMargin(10)
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Base, QColor(0, 0, 0, 0))
        self.setPalette(palette)
        self._chrome_init()


class AnimatedComboBox(_ChromeMixin, QComboBox):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._chrome_init()
    def showPopup(self) -> None:
        super().showPopup()
        popup = self.view().window()
        if popup is self.window() or not popup.isVisible():
            return
        MotionService.instance().animate(
            f"combo-popup-{id(self)}", 1.0, popup.setWindowOpacity,
            duration_key="fast", easing="enter", start=0.0,
        )

    def hidePopup(self) -> None:
        MotionService.instance().stop(f"combo-popup-{id(self)}")
        popup = self.view().window()
        if popup is not self.window():
            popup.setWindowOpacity(1.0)
        super().hidePopup()
