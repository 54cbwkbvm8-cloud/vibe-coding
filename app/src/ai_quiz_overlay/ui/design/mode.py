"""Resolve the active light/dark mode from the application palette."""

from __future__ import annotations

from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication, QWidget


def palette_mode(palette: QPalette) -> str:
    return "dark" if palette.color(QPalette.ColorRole.Window).lightness() < 128 else "light"


def widget_mode(widget: QWidget) -> str:
    app = QApplication.instance()
    palette = app.palette() if app is not None else widget.palette()
    return palette_mode(palette)
