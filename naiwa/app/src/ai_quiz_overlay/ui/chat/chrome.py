"""One-pixel dividers drawn above the chat content."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ..design.mode import widget_mode
from ..design.theme import TOKENS


class ChromeOverlay(QWidget):
    """Draws the top-bar and composer dividers edge to edge.

    The vertical divider is painted by the sidebar backdrop; these lines start
    at the divider and reach the window's right edge, so the three lines meet.
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("ChromeOverlay")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self._sidebar = None
        self._title_bar = None
        self._input_bar = None
        self._compact_bar = None
        self._compact = False
        self._settings = False
        self._settings_start = 0

    def set_sources(self, sidebar, title_bar, input_bar, compact_bar) -> None:
        self._sidebar = sidebar
        self._title_bar = title_bar
        self._input_bar = input_bar
        self._compact_bar = compact_bar
        self.update()

    def set_compact(self, compact: bool) -> None:
        self._compact = compact
        self.update()

    def set_settings(self, active: bool, start: int = 0) -> None:
        self._settings = active
        self._settings_start = int(start)
        self.update()

    def _start_x(self) -> int:
        if self._settings:
            return self._settings_start
        window = self.parentWidget()
        if window is None:
            return 12
        if self._sidebar is not None and self._sidebar.isVisible():
            return self._sidebar.mapTo(window, QPoint(self._sidebar.width() - 1, 0)).x()
        return 12

    def paintEvent(self, _event) -> None:
        if self._title_bar is None:
            return
        colors = TOKENS[widget_mode(self)]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setPen(QPen(QColor(colors["border"]), 1))
        window = self.parentWidget()
        if window is None:
            return
        start = max(0, self._start_x())
        right = self.width() - 1
        top = self._title_bar.mapTo(window, QPoint(0, self._title_bar.height())).y() - 1
        if right > start:
            painter.drawLine(start, top, right, top)
        input_bar = self._compact_bar if self._compact else self._input_bar
        if input_bar is not None and input_bar.isVisible():
            bottom = input_bar.mapTo(window, QPoint(0, 0)).y()
            if right > start:
                painter.drawLine(start, bottom, right, bottom)
        painter.end()
