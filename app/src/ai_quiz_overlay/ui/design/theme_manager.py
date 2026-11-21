"""Light / dark / follow-system theme switching."""

from __future__ import annotations

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QGuiApplication

from . import emphasis
from .qss import build_palette, build_qss

MODES = ("light", "dark", "system")


class ThemeManager(QObject):
    changed = Signal(str)

    def __init__(self, app=None, mode: str = "system") -> None:
        super().__init__()
        self._app = app
        self._mode = mode if mode in MODES else "system"
        hints = QGuiApplication.styleHints()
        try:
            hints.colorSchemeChanged.connect(self._on_system_changed)
        except AttributeError:
            pass

    @property
    def mode(self) -> str:
        return self._mode

    def system_mode(self) -> str:
        hints = QGuiApplication.styleHints()
        scheme = hints.colorScheme()
        return "dark" if scheme == Qt.ColorScheme.Dark else "light"

    def resolved(self) -> str:
        return self.system_mode() if self._mode == "system" else self._mode

    def set_mode(self, mode: str) -> None:
        if mode not in MODES or mode == self._mode:
            return
        self._mode = mode
        self.apply()
        self.changed.emit(self.resolved())

    @property
    def emphasis(self) -> str:
        return emphasis.current()

    def set_emphasis(self, preset: str) -> None:
        if emphasis.apply(preset):
            self.apply()
            self.changed.emit(self.resolved())

    def apply(self) -> None:
        app = self._app or QGuiApplication.instance()
        if app is None:
            return
        mode = self.resolved()
        app.setStyleSheet(build_qss(mode))
        app.setPalette(build_palette(mode))

    def _on_system_changed(self, _scheme) -> None:
        if self._mode == "system":
            self.apply()
            self.changed.emit(self.resolved())