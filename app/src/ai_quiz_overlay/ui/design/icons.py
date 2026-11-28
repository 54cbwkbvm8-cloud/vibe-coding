"""Monochrome line icons shared by the chat window."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def paint_icon(painter: QPainter, kind: str, rect: QRectF, color: QColor,
               stroke: float = 1.5) -> None:
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(color, stroke, Qt.PenStyle.SolidLine,
               Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    cx, cy = rect.center().x(), rect.center().y()

    if kind in ("minimize",):
        painter.drawLine(QPointF(x + w * 0.25, cy), QPointF(x + w * 0.75, cy))
    elif kind == "tray":
        painter.drawLine(QPointF(x + w * 0.25, y + h * 0.64),
                         QPointF(x + w * 0.75, y + h * 0.64))
        painter.drawLine(QPointF(x + w * 0.38, y + h * 0.36),
                         QPointF(cx, y + h * 0.56))
        painter.drawLine(QPointF(x + w * 0.62, y + h * 0.36),
                         QPointF(cx, y + h * 0.56))
    elif kind == "compact":
        painter.drawRect(QRectF(x + w * 0.22, y + h * 0.26, w * 0.34, h * 0.34))
        painter.drawRect(QRectF(x + w * 0.44, y + h * 0.44, w * 0.34, h * 0.34))
    elif kind == "expand":
        painter.drawRect(QRectF(x + w * 0.18, y + h * 0.18, w * 0.40, h * 0.40))
        painter.drawRect(QRectF(x + w * 0.42, y + h * 0.42, w * 0.40, h * 0.40))
    elif kind in ("back", "forward"):
        direction = -1 if kind == "back" else 1
        tip = cx + direction * w * 0.26
        inner = cx + direction * w * 0.04
        tail = cx - direction * w * 0.26
        painter.drawLine(QPointF(tail, cy), QPointF(tip, cy))
        painter.drawLine(QPointF(inner, cy - h * 0.20), QPointF(tip, cy))
        painter.drawLine(QPointF(inner, cy + h * 0.20), QPointF(tip, cy))
    elif kind == "reload":
        painter.drawArc(QRectF(cx - w * 0.25, cy - h * 0.25, w * 0.50, h * 0.50),
                        45 * 16, 315 * 16)
        painter.drawLine(QPointF(cx + w * 0.25, cy), QPointF(cx + w * 0.25, cy - h * 0.24))
        painter.drawLine(QPointF(cx + w * 0.25, cy), QPointF(cx + w * 0.04, cy))
    elif kind == "pin":
        path = QPainterPath()
        path.moveTo(cx, y + h * 0.22)
        path.lineTo(cx + w * 0.14, y + h * 0.38)
        path.lineTo(cx + w * 0.08, y + h * 0.56)
        path.lineTo(cx - w * 0.08, y + h * 0.56)
        path.lineTo(cx - w * 0.14, y + h * 0.38)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(QPointF(cx, y + h * 0.56), QPointF(cx, y + h * 0.78))
    elif kind == "settings":
        painter.drawEllipse(QPointF(cx, cy), w * 0.19, h * 0.19)
        for index in range(6):
            import math
            angle = math.radians(index * 60)
            inner = QPointF(cx + math.cos(angle) * w * 0.25,
                            cy + math.sin(angle) * h * 0.25)
            outer = QPointF(cx + math.cos(angle) * w * 0.36,
                            cy + math.sin(angle) * h * 0.36)
            painter.drawLine(inner, outer)
    elif kind == "person":
        painter.drawEllipse(QPointF(cx, y + h * 0.34), w * 0.18, h * 0.18)
        path = QPainterPath()
        path.moveTo(x + w * 0.22, y + h * 0.78)
        path.cubicTo(x + w * 0.28, y + h * 0.52, x + w * 0.72, y + h * 0.52,
                     x + w * 0.78, y + h * 0.78)
        painter.drawPath(path)
    elif kind == "persona":
        path = QPainterPath()
        path.moveTo(cx, y + h * 0.72)
        path.cubicTo(x + w * 0.12, y + h * 0.48, x + w * 0.18, y + h * 0.26,
                     cx, y + h * 0.38)
        path.cubicTo(x + w * 0.82, y + h * 0.26, x + w * 0.88, y + h * 0.48,
                     cx, y + h * 0.72)
        painter.drawPath(path)
    elif kind == "plug":
        painter.drawRoundedRect(QRectF(cx - w * 0.18, y + h * 0.42,
                                       w * 0.36, h * 0.30), w * 0.08, w * 0.08)
        painter.drawLine(QPointF(cx - w * 0.10, y + h * 0.42),
                         QPointF(cx - w * 0.10, y + h * 0.25))
        painter.drawLine(QPointF(cx + w * 0.10, y + h * 0.42),
                         QPointF(cx + w * 0.10, y + h * 0.25))
        painter.drawLine(QPointF(cx, y + h * 0.72), QPointF(cx, y + h * 0.84))
    elif kind == "keyboard":
        painter.drawRoundedRect(QRectF(x + w * 0.16, y + h * 0.34,
                                       w * 0.68, h * 0.34), w * 0.06, w * 0.06)
        for row, count in ((0.44, 4), (0.54, 4), (0.64, 3)):
            for index in range(count):
                px = x + w * (0.26 + index * 0.13)
                painter.drawPoint(QPointF(px, y + h * row))
    elif kind == "palette":
        painter.drawEllipse(QPointF(cx, cy), w * 0.34, h * 0.34)
        painter.drawEllipse(QPointF(cx - w * 0.12, cy - h * 0.10), w * 0.05, h * 0.05)
        painter.drawEllipse(QPointF(cx, cy + h * 0.14), w * 0.05, h * 0.05)
        painter.drawEllipse(QPointF(cx + w * 0.14, cy - h * 0.04), w * 0.05, h * 0.05)
    elif kind == "eye":
        path = QPainterPath()
        path.moveTo(x + w * 0.16, cy)
        path.cubicTo(x + w * 0.32, y + h * 0.28, x + w * 0.68, y + h * 0.28,
                     x + w * 0.84, cy)
        path.cubicTo(x + w * 0.68, y + h * 0.72, x + w * 0.32, y + h * 0.72,
                     x + w * 0.16, cy)
        painter.drawPath(path)
        painter.drawEllipse(QPointF(cx, cy), w * 0.11, h * 0.11)
    elif kind == "paw":
        painter.drawEllipse(QPointF(cx, cy + h * 0.10), w * 0.18, h * 0.15)
        for dx, dy in ((-0.20, -0.14), (0.0, -0.22), (0.20, -0.14)):
            painter.drawEllipse(QPointF(cx + w * dx, cy + h * dy), w * 0.08, h * 0.08)
    elif kind == "sliders":
        for index, dy in enumerate((-0.18, 0.0, 0.18)):
            painter.drawLine(QPointF(x + w * 0.22, cy + h * dy),
                             QPointF(x + w * 0.78, cy + h * dy))
            px = x + w * (0.36 + index * 0.14)
            painter.setBrush(color)
            painter.drawEllipse(QPointF(px, cy + h * dy), w * 0.06, h * 0.06)
            painter.setBrush(Qt.BrushStyle.NoBrush)
    elif kind == "menu":
        for factor in (0.32, 0.5, 0.68):
            painter.drawLine(QPointF(x + w * 0.25, y + h * factor),
                             QPointF(x + w * 0.75, y + h * factor))
    elif kind == "mic":
        painter.drawRoundedRect(
            QRectF(cx - w * 0.12, y + h * 0.22, w * 0.24, h * 0.34),
            w * 0.12, w * 0.12)
        painter.drawArc(QRectF(cx - w * 0.24, y + h * 0.36, w * 0.48, h * 0.34),
                        200 * 16, 140 * 16)
        painter.drawLine(QPointF(cx, y + h * 0.72), QPointF(cx, y + h * 0.82))
    elif kind == "paperclip":
        painter.drawRoundedRect(
            QRectF(x + w * 0.34, y + h * 0.12, w * 0.32, h * 0.76),
            w * 0.16, w * 0.16)
        painter.drawLine(QPointF(x + w * 0.5, y + h * 0.3),
                         QPointF(x + w * 0.5, y + h * 0.7))
    elif kind == "camera":
        painter.drawRoundedRect(QRectF(x + w * 0.18, y + h * 0.32,
                                       w * 0.64, h * 0.42), w * 0.08, w * 0.08)
        painter.drawEllipse(QPointF(cx, y + h * 0.53), w * 0.12, h * 0.12)
        painter.drawLine(QPointF(x + w * 0.34, y + h * 0.32),
                         QPointF(x + w * 0.38, y + h * 0.24))
        painter.drawLine(QPointF(x + w * 0.38, y + h * 0.24),
                         QPointF(x + w * 0.62, y + h * 0.24))
        painter.drawLine(QPointF(x + w * 0.62, y + h * 0.24),
                         QPointF(x + w * 0.66, y + h * 0.32))
    elif kind == "send":
        painter.drawLine(QPointF(cx, y + h * 0.72), QPointF(cx, y + h * 0.28))
        painter.drawLine(QPointF(cx, y + h * 0.28), QPointF(x + w * 0.32, y + h * 0.46))
        painter.drawLine(QPointF(cx, y + h * 0.28), QPointF(x + w * 0.68, y + h * 0.46))
    elif kind == "stop":
        painter.setBrush(color)
        painter.drawRect(QRectF(cx - w * 0.16, cy - h * 0.16, w * 0.32, h * 0.32))
    elif kind == "copy":
        painter.drawRoundedRect(QRectF(x + w * 0.30, y + h * 0.30,
                                       w * 0.42, h * 0.42), w * 0.08, w * 0.08)
        painter.drawRoundedRect(QRectF(x + w * 0.20, y + h * 0.20,
                                       w * 0.32, h * 0.32), w * 0.06, w * 0.06)
    elif kind == "close":
        painter.drawLine(QPointF(x + w * 0.34, y + h * 0.34),
                         QPointF(x + w * 0.66, y + h * 0.66))
        painter.drawLine(QPointF(x + w * 0.66, y + h * 0.34),
                         QPointF(x + w * 0.34, y + h * 0.66))
    elif kind in ("info", "error"):
        painter.drawEllipse(QPointF(cx, cy), w * 0.34, h * 0.34)
        if kind == "info":
            painter.drawLine(QPointF(cx, cy - h * 0.16), QPointF(cx, cy + h * 0.18))
            painter.setBrush(color)
            painter.drawEllipse(QPointF(cx, cy - h * 0.24), w * 0.035, h * 0.035)
        else:
            painter.drawLine(QPointF(cx, cy - h * 0.16), QPointF(cx, cy + h * 0.10))
            painter.setBrush(color)
            painter.drawEllipse(QPointF(cx, cy + h * 0.22), w * 0.035, h * 0.035)
    painter.restore()



def line_icon(kind: str, color: QColor, size: int = 18) -> QIcon:
    icon = QIcon()
    for scale in (1, 2, 3):
        pixmap = QPixmap(size * scale, size * scale)
        pixmap.setDevicePixelRatio(scale)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        paint_icon(painter, kind, QRectF(0, 0, size, size), color)
        painter.end()
        icon.addPixmap(pixmap)
    return icon
