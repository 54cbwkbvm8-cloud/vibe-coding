"""Full-bleed sidebar backdrop clipped by the window's left rounded corners."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from ..design.mode import widget_mode
from ..design.radius import BASE_RADIUS
from ..design.theme import TOKENS


class RoundedScrim(QWidget):
    """Semi-transparent overlay clipped to the window's rounded corners."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("ChatScrim")
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1),
                            BASE_RADIUS, BASE_RADIUS)
        painter.fillPath(path, QColor(0, 0, 0, 102))
        painter.end()


class SidebarBackdrop(QWidget):
    """Paint surfaceAlt from the window edge to the divider.

    The left corners use the window radius; the right edge is square because
    the divider line runs straight from top to bottom.
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("SidebarBackdrop")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)

    def paintEvent(self, _event) -> None:
        colors = TOKENS[widget_mode(self)]
        width, height = self.width(), self.height()
        if width <= 0 or height <= 0:
            return
        radius = min(BASE_RADIUS, width // 2, height // 2)
        inset = 0.5
        right = width - inset
        bottom = height - inset
        path = QPainterPath()
        path.moveTo(radius + inset, inset)
        path.lineTo(right, inset)
        path.lineTo(right, bottom)
        path.lineTo(radius + inset, bottom)
        path.arcTo(QRectF(inset, bottom - 2 * radius, 2 * radius, 2 * radius),
                   270, -90)
        path.lineTo(inset, radius + inset)
        path.arcTo(QRectF(inset, inset, 2 * radius, 2 * radius), 180, -90)
        path.closeSubpath()

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colors["surfaceAlt"]))
        painter.drawPath(path)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(colors["border"]), 1))
        painter.drawPath(path)
        painter.end()


class SettingsNavBackdrop(QWidget):
    """Full-bleed settings navigation background below the top bar."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("SettingsNavBackdrop")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)

    def paintEvent(self, _event) -> None:
        colors = TOKENS[widget_mode(self)]
        width, height = self.width(), self.height()
        if width <= 0 or height <= 0:
            return
        radius = min(BASE_RADIUS, width // 2, height // 2)
        inset = 0.5
        path = QPainterPath()
        path.moveTo(inset, inset)
        path.lineTo(width - inset, inset)
        path.lineTo(width - inset, height - inset)
        path.lineTo(radius + inset, height - inset)
        path.arcTo(QRectF(inset, height - inset - 2 * radius, 2 * radius, 2 * radius),
                   270, -90)
        path.lineTo(inset, inset)
        path.closeSubpath()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colors["surfaceAlt"]))
        painter.drawPath(path)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(colors["border"]), 1))
        painter.drawPath(path)
        painter.end()
