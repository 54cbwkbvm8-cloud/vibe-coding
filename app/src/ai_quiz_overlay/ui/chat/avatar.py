"""Circular avatar (28 px so radius 14 is exactly a circle)."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPalette, QPixmap
from PySide6.QtWidgets import QWidget

from ..design.mode import widget_mode
from ..design.theme import TOKENS


class Avatar(QWidget):
    def __init__(self, text: str = "奶", size: int = 28,
                 pixmap: QPixmap | None = None, icon: str = "",
                 parent=None) -> None:
        super().__init__(parent)
        self._text = text
        self._pixmap = pixmap
        self._icon = icon
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAutoFillBackground(False)

    def set_pixmap(self, pixmap: QPixmap | None) -> None:
        self._pixmap = pixmap
        self.update()

    def set_text(self, text: str) -> None:
        self._text = text
        self.update()

    def set_icon(self, icon: str) -> None:
        self._icon = icon
        self.update()

    def paintEvent(self, _event) -> None:
        mode = widget_mode(self)
        colors = TOKENS[mode]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect())
        path = QPainterPath()
        path.addEllipse(rect)
        painter.setClipPath(path)
        painter.fillPath(path, QColor(colors["accent"]))
        if self._pixmap is not None and not self._pixmap.isNull():
            scaled = self._pixmap.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                         Qt.TransformationMode.SmoothTransformation)
            painter.drawPixmap(rect.toRect(), scaled)
        elif self._icon:
            from ..design.icons import paint_icon

            paint_icon(painter, self._icon, rect.adjusted(6, 6, -6, -6),
                       QColor(colors["accentText"]), 1.6)
        else:
            painter.setPen(QColor(colors["accentText"]))
            font = self.font()
            font.setPixelSize(max(11, int(self.height() * 0.42)))
            font.setBold(True)
            painter.setFont(font)
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self._text)
        painter.end()
