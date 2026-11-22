"""Fading modal scrim used by Dialog.exec()."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

from .motion import MotionService


class ModalScrim(QWidget):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self._t = 0.0
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setGeometry(parent.rect())
        self.hide()

    def show_fade(self) -> None:
        self.show()
        self.raise_()
        MotionService.instance().animate(
            "dialog-scrim", 1.0, self._set_t,
            duration_key="fast", easing="enter",
        )

    def hide_fade(self) -> None:
        MotionService.instance().animate(
            "dialog-scrim", 0.0, self._set_t,
            duration_key="fast", easing="exit", done=self.hide,
        )

    def _set_t(self, value: float) -> None:
        self._t = value
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0, round(90 * self._t)))
        painter.end()
