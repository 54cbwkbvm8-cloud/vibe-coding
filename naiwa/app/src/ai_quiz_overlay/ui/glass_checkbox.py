"""Checkbox with an explicit check mark, black/white design tokens."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QCheckBox, QWidget

from .design.mode import widget_mode
from .design.radius import radius_for_size
from .design.theme import RADIUS, TOKENS


class GlassCheckBox(QCheckBox):
    """Kept as a class for existing settings code; painted with new tokens."""

    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(32)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def paintEvent(self, _event: QPaintEvent) -> None:
        colors = TOKENS[widget_mode(self)]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        size = 16.0
        indicator = QRectF(1.0, (self.height() - size) / 2, size, size)
        checked = self.checkState() == Qt.CheckState.Checked
        radius = int(RADIUS["checkbox"])

        if checked:
            fill = QColor(colors["accent"])
            border = QColor(colors["accent"])
        else:
            fill = QColor(colors["surface"])
            border = QColor(colors["borderStrong"])
        if self.underMouse() and not checked:
            fill = QColor(colors["surfaceAlt"])
        if not self.isEnabled():
            fill = QColor(colors["surfaceAlt"])
            border = QColor(colors["border"])

        painter.setPen(QPen(border, 1))
        painter.setBrush(fill)
        painter.drawRoundedRect(indicator, radius, radius)

        if checked:
            painter.setPen(QPen(QColor(colors["accentText"]), 2,
                                Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                                Qt.PenJoinStyle.RoundJoin))
            painter.drawPolyline([
                QPointF(indicator.left() + 3.5, indicator.center().y()),
                QPointF(indicator.left() + 6.5, indicator.bottom() - 3.5),
                QPointF(indicator.right() - 3.0, indicator.top() + 4.0),
            ])

        text_color = QColor(colors["text"] if self.isEnabled()
                            else colors["textDisabled"])
        painter.setPen(text_color)
        text_rect = QRectF(indicator.right() + 8, 0,
                           max(0, self.width() - indicator.right() - 8),
                           self.height())
        painter.drawText(text_rect,
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         self.text())
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(colors["focus"]), 2))
            painter.drawRoundedRect(indicator.adjusted(-2, -2, 2, 2),
                                    radius + 2, radius + 2)
        painter.end()
