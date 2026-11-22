"""Small custom controls for the chat shell."""

from __future__ import annotations

import math

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPalette, QPen
from PySide6.QtWidgets import QAbstractButton, QSizePolicy, QWidget

from ..design.radius import BASE_RADIUS, radius_for_size
from ..design.mode import widget_mode
from ..design.motion import MotionService
from ..design.theme import TOKENS
from ..design.icons import paint_icon


class ShortcutButton(QAbstractButton):
    """Full-width secondary button with a small shortcut badge."""

    def __init__(self, text: str, shortcut: str, parent=None) -> None:
        super().__init__(parent)
        self.setText(text)
        self.shortcut = shortcut
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFixedHeight(36)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:
        return QSize(200, 36)

    def paintEvent(self, _event) -> None:
        mode = widget_mode(self)
        colors = TOKENS[mode]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        fill = QColor(colors["control"])
        border = QColor(colors["controlBorder"])
        if self.underMouse():
            fill = QColor(colors["controlHover"])
        if self.isDown():
            fill = QColor(colors["controlPressed"])
        painter.setPen(QPen(border, 1))
        painter.setBrush(fill)
        painter.drawRoundedRect(rect, BASE_RADIUS, BASE_RADIUS)

        font = QFont(self.font())
        font.setPixelSize(14)
        painter.setFont(font)
        painter.setPen(QColor(colors["text"]))
        painter.drawText(rect.adjusted(14, 0, -70, 0),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         self.text())

        badge_font = QFont(self.font())
        badge_font.setPixelSize(11)
        painter.setFont(badge_font)
        badge_metrics = painter.fontMetrics()
        badge_w = badge_metrics.horizontalAdvance(self.shortcut) + 12
        badge = QRectF(rect.right() - badge_w - 8, rect.center().y() - 10,
                       badge_w, 20)
        badge_radius = radius_for_size(badge.width(), badge.height())
        painter.setPen(QPen(QColor(colors["controlBorder"]), 1))
        painter.setBrush(QColor(colors["well"]))
        painter.drawRoundedRect(badge, badge_radius, badge_radius)
        painter.setPen(QColor(colors["textMuted"]))
        painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, self.shortcut)

        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(colors["focus"]), 2))
            painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), BASE_RADIUS, BASE_RADIUS)
        painter.end()


class NavRow(QAbstractButton):
    """Linear icon + label row used for 人设 / 设置."""

    def __init__(self, icon: str, text: str, parent=None) -> None:
        super().__init__(parent)
        self.icon = icon
        self.setText(text)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFixedHeight(40)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._hover_t = 0.0
        self._keyboard_focus = False
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def sizeHint(self) -> QSize:
        return QSize(160, 40)

    def enterEvent(self, event) -> None:
        MotionService.instance().animate(
            f"nav-hover-{id(self)}", 1.0, self._set_hover,
            duration_key="fast", easing="standard",
        )
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        MotionService.instance().animate(
            f"nav-hover-{id(self)}", 0.0, self._set_hover,
            duration_key="fast", easing="standard",
        )
        super().leaveEvent(event)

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

    def _set_hover(self, value: float) -> None:
        self._hover_t = value
        self.update()

    def paintEvent(self, _event) -> None:
        mode = widget_mode(self)
        colors = TOKENS[mode]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        radius = radius_for_size(rect.width(), rect.height())
        base = QColor(colors["control"])
        hover = QColor(colors["controlHover"])
        t = max(0.0, min(1.0, self._hover_t))
        enabled = self.isEnabled()
        if enabled:
            fill = QColor(
                round(base.red() + (hover.red() - base.red()) * t),
                round(base.green() + (hover.green() - base.green()) * t),
                round(base.blue() + (hover.blue() - base.blue()) * t),
            )
            border = QColor(colors["controlBorderHover"] if t > 0.2
                            else colors["controlBorder"])
            if self.isDown():
                fill = QColor(colors["controlPressed"])
            ink = QColor(colors["text"])
        else:
            fill = QColor(colors["controlDisabled"])
            border = QColor(colors["borderSubtle"])
            ink = QColor(colors["textDisabled"])
        painter.setPen(QPen(border, 1))
        painter.setBrush(fill)
        painter.drawRoundedRect(rect, radius, radius)
        painter.setPen(ink)
        icon_y = (self.height() - 18) / 2
        paint_icon(painter, self.icon, QRectF(10, icon_y, 18, 18), ink, 1.5)
        font = QFont(self.font())
        font.setPixelSize(14)
        painter.setFont(font)
        painter.drawText(rect.adjusted(38, 0, -8, 0),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         self.text())
        if self._keyboard_focus and self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(colors["focus"]), 2))
            painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius, radius)
        painter.end()


class StatusDot(QWidget):
    """A tiny monochrome dot; text lives beside it."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(8, 8)
        self._state = "idle"
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(60)
        self._timer.timeout.connect(self._tick)

    def set_state(self, state: str) -> None:
        self._state = state
        self._sync_timer()
        self.update()

    def showEvent(self, event) -> None:
        self._sync_timer()
        super().showEvent(event)

    def hideEvent(self, event) -> None:
        self._timer.stop()
        super().hideEvent(event)

    def _sync_timer(self) -> None:
        busy = self._state in ("thinking", "answering", "listening")
        if busy and self.isVisible():
            self._timer.start()
        else:
            self._timer.stop()

    def _tick(self) -> None:
        self._phase = (self._phase + 0.08) % 1.0
        self.update()

    def paintEvent(self, _event) -> None:
        mode = widget_mode(self)
        colors = TOKENS[mode]
        color = QColor(colors["textMuted"])
        if self._state in ("thinking", "answering", "listening"):
            # The pale accent is a fill, not a foreground; a status dot must
            # still reach 3:1 against the surface.
            color = QColor(colors["focus"])
        elif self._state == "error":
            color = QColor(colors["danger"])
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        busy = self._state in ("thinking", "answering", "listening")
        if busy:
            wave = 0.5 + 0.5 * math.sin(self._phase * 6.283185)
            color.setAlphaF(0.55 + 0.45 * wave)
            inset = 0.5 * (1.0 - wave)
            painter.setBrush(color)
            painter.drawEllipse(
                QRectF(self.rect()).adjusted(inset, inset, -inset, -inset))
        else:
            painter.setBrush(color)
            painter.drawEllipse(QRectF(self.rect()))
        painter.end()
