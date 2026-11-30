"""Take a user-requested frame only after the desktop pet acknowledges hiding."""
from __future__ import annotations

from concurrent.futures import Future
from typing import Callable

from PySide6.QtCore import QObject, Qt, Signal, Slot

from ...logging_config import log_event
from .listener import PetBridgeListener
from .process import desktop_pet_exists
from .protocol import ProtocolError


class PetCapture(QObject):
    _hide_done = Signal(object)

    def __init__(self, bridge: PetBridgeListener, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._bridge = bridge
        self._capture = None
        self._hide_done.connect(self._on_hide_done, Qt.ConnectionType.QueuedConnection)

    @property
    def pending(self) -> bool:
        return self._capture is not None

    def grab(self, screen, ready: Callable) -> None:
        if self.pending:
            ready(None, True)
            return
        if not self._bridge.connected:
            if desktop_pet_exists():
                log_event('capture_pet_hide_unavailable')
                ready(None, True)
            else:
                ready(self._grab_window(screen), False)
            return
        future = self._bridge.submit('capture.hide', {}, 800)
        if future is None:
            ready(None, True)
            return
        self._capture = (screen, ready, future)
        future.add_done_callback(self._hide_done.emit)

    def cancel(self) -> None:
        if self._capture is not None:
            screen, _, future = self._capture
            self._capture = (screen, None, future)

    @staticmethod
    def _grab_window(screen):
        try:
            return screen.grabWindow(0)
        except (OSError, RuntimeError) as error:
            log_event('screen_grab_unavailable', error_type=type(error).__name__)
            return None

    @Slot(object)
    def _on_hide_done(self, result: Future) -> None:
        capture = self._capture
        if capture is None or capture[2] is not result:
            return
        self._capture = None
        screen, ready, _ = capture
        try:
            result.result()
        except (OSError, ProtocolError) as error:
            log_event('capture_pet_hide_unavailable', error_type=type(error).__name__)
            if ready is not None:
                ready(None, True)
            return
        try:
            frame = self._grab_window(screen) if ready is not None else None
        finally:
            self._bridge.submit('capture.restore', {}, 800)
        if ready is not None:
            ready(frame, False)
