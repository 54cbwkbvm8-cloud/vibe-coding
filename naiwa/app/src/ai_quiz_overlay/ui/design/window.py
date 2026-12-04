"""Rounded window geometry shared by previews and the real frameless shells.

The radius comes from the single ``radius.base`` token. Painting is
antialiased; ``window_mask`` is only for hit-testing and child clipping, where
Qt's binary mask cannot antialias.
"""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPixmap, QRegion
from PySide6.QtWidgets import QApplication, QWidget

from .radius import BASE_RADIUS
from .theme import TOKENS


def window_path(rect: QRectF, radius: int | None = None) -> QPainterPath:
    value = BASE_RADIUS if radius is None else radius
    path = QPainterPath()
    path.addRoundedRect(rect, value, value)
    return path


def window_mask(widget: QWidget, radius: int | None = None) -> None:
    """Clip the widget for hit-testing; paint antialiased edges separately."""
    path = window_path(QRectF(widget.rect()), radius)
    widget.setMask(QRegion(path.toFillPolygon().toPolygon()))


def paint_window_background(widget: QWidget, painter: QPainter, mode: str) -> None:
    colors = TOKENS[mode]
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = window_path(QRectF(widget.rect()))
    painter.fillPath(path, QColor(colors["bg"]))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(colors["border"]), 1))
    painter.drawPath(path)


def render_window_preview(widget: QWidget, mode: str, margin: int = 28) -> QImage:
    """Render a window on a flat backdrop with an antialiased outer radius."""
    widget.show()
    QApplication.processEvents()
    pixmap = widget.grab()
    widget.hide()
    return compose_window_pixmap(pixmap, mode, margin=margin)


def compose_window_pixmap(pixmap: QPixmap, mode: str, margin: int = 28,
                          radius: int | None = None,
                          backdrop: QColor | None = None) -> QImage:
    colors = TOKENS[mode]
    scale = pixmap.devicePixelRatio() or 1.0
    source = pixmap.toImage()
    source.setDevicePixelRatio(1.0)
    width, height = source.width(), source.height()
    edge = int(round((BASE_RADIUS if radius is None else radius) * scale))
    pad = int(round(margin * scale))
    if backdrop is None:
        backdrop = QColor("#BFBFBF" if mode == "light" else "#3A3A3A")

    # All drawing below is in device pixels; the device-pixel-ratio marker is
    # attached only after painting so QPainter does not scale coordinates twice.
    masked = QImage(width, height, QImage.Format.Format_ARGB32)
    masked.fill(0)
    painter = QPainter(masked)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.drawImage(0, 0, source)
    painter.end()

    mask = QImage(width, height, QImage.Format.Format_ARGB32)
    mask.fill(0)
    painter = QPainter(mask)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#FFFFFF"))
    painter.drawRoundedRect(QRectF(0, 0, width, height), edge, edge)
    painter.end()

    painter = QPainter(masked)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
    painter.drawImage(0, 0, mask)
    painter.end()

    canvas = QImage(width + pad * 2, height + pad * 2, QImage.Format.Format_ARGB32)
    canvas.fill(backdrop)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.drawImage(pad, pad, masked)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(colors["border"]), max(1, int(round(scale)))))
    painter.drawRoundedRect(QRectF(pad, pad, width, height), edge, edge)
    painter.end()
    canvas.setDevicePixelRatio(scale)
    return canvas