"""Flat rounded surface for frameless dialogs (no glass or gradients)."""

from __future__ import annotations

from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QPainter, QPen

from .mode import widget_mode
from .radius import BASE_RADIUS
from .theme import TOKENS


def paint_flat_surface(widget, painter: QPainter, opacity: float = 1.0,
                       fill_key: str = "surface") -> None:
    colors = TOKENS[widget_mode(widget)]
    fill = QColor(colors[fill_key])
    fill.setAlphaF(max(0.0, min(1.0, opacity)) * fill.alphaF())
    border = QColor(colors["border"])
    border.setAlphaF(fill.alphaF())
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    rect = QRectF(widget.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
    painter.setPen(QPen(border, 1))
    painter.setBrush(fill)
    painter.drawRoundedRect(rect, BASE_RADIUS, BASE_RADIUS)
    painter.restore()