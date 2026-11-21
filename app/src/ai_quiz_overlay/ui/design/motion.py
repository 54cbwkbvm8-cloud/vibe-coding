"""Deterministic, interruptible motion primitives.

A single QTimer drives only the animations that are currently alive.  A keyed
animation can be retargeted from its current value, so fast hover/leave or
repeated page changes never queue or jump.
"""

from __future__ import annotations

import ctypes
import os
import sys
import time
from dataclasses import dataclass, field
from typing import Callable

from PySide6.QtCore import QAbstractNativeEventFilter, QEasingCurve, QObject, QTimer

from .theme import MOTION

SPI_GETCLIENTAREAANIMATION = 0x1042

EASINGS = {
    "enter": (0.2, 0.0, 0.0, 1.0),
    "exit": (0.3, 0.0, 1.0, 1.0),
    "standard": (0.4, 0.0, 0.2, 1.0),
    "linear": (0.0, 0.0, 1.0, 1.0),
}


def system_animations_enabled() -> bool:
    if sys.platform != "win32":
        return True
    try:
        value = ctypes.c_int(1)
        ok = ctypes.windll.user32.SystemParametersInfoW(
            SPI_GETCLIENTAREAANIMATION, 0, ctypes.byref(value), 0
        )
        return bool(ok) and bool(value.value)
    except Exception:
        return True


def _easing(name: str) -> QEasingCurve:
    curve = QEasingCurve(QEasingCurve.Type.BezierSpline)
    points = EASINGS.get(name, EASINGS["standard"])
    curve.setCustomType(lambda t, p=points: _bezier(t, p))
    return curve


def _bezier(t: float, points: tuple[float, float, float, float]) -> float:
    """Cubic Bezier easing with fixed endpoints (0,0) and (1,1)."""
    x1, y1, x2, y2 = points
    # Solve x(u)=t by bisection, then evaluate y(u).
    low, high = 0.0, 1.0
    for _ in range(18):
        u = (low + high) / 2.0
        x = 3 * (1 - u) * (1 - u) * u * x1 + 3 * (1 - u) * u * u * x2 + u ** 3
        if x < t:
            low = u
        else:
            high = u
    u = (low + high) / 2.0
    return 3 * (1 - u) * (1 - u) * u * y1 + 3 * (1 - u) * u * u * y2 + u ** 3


@dataclass
class Motion:
    key: str
    start_value: float
    end_value: float
    duration_ms: int
    easing: str
    apply: Callable[[float], None]
    done: Callable[[], None] | None = None
    started: float = 0.0
    current: float = 0.0
    finished: bool = False
    extra: dict = field(default_factory=dict)

    def value_at(self, elapsed_ms: float) -> float:
        if self.duration_ms <= 0:
            return self.end_value
        t = max(0.0, min(1.0, elapsed_ms / self.duration_ms))
        if t >= 1.0:
            return self.end_value
        eased = _bezier(t, EASINGS.get(self.easing, EASINGS["standard"]))
        return self.start_value + (self.end_value - self.start_value) * eased


class MotionService(QObject):
    _instance: "MotionService | None" = None

    @classmethod
    def instance(cls) -> "MotionService":
        if cls._instance is None:
            cls._instance = MotionService()
        return cls._instance

    def __init__(self) -> None:
        super().__init__()
        self._motions: dict[str, Motion] = {}
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self._clock = time.monotonic
        self._fake_ms: float | None = None
        self._multiplier = 1.0 if system_animations_enabled() else 0.0
        self._mode = "system"
        if os.environ.get("NAIWA_REDUCE_MOTION") == "1":
            self._multiplier = 0.0
        if os.environ.get("NAIWA_MOTION_TEST") == "1":
            self.use_test_clock(True)

    def use_test_clock(self, enabled: bool) -> None:
        if enabled:
            self._fake_ms = 0.0
            self._timer.stop()
        else:
            self._fake_ms = None

    def advance(self, milliseconds: float) -> None:
        if self._fake_ms is None:
            self._fake_ms = 0.0
        self._fake_ms += max(0.0, float(milliseconds))
        self._tick()

    def set_mode(self, mode: str) -> None:
        self._mode = mode if mode in ("system", "on", "off") else "system"
        if self._mode == "off":
            self._multiplier = 0.0
        elif self._mode == "on":
            self._multiplier = 1.0
        else:
            self._multiplier = 1.0 if system_animations_enabled() else 0.0
        if self._multiplier == 0.0:
            self.finish_all()

    def refresh_system(self) -> None:
        if self._mode == "system":
            self.set_mode("system")

    @property
    def multiplier(self) -> float:
        return self._multiplier

    @property
    def active_count(self) -> int:
        return len(self._motions)

    def animate(
        self,
        key: str,
        target: float,
        apply: Callable[[float], None],
        duration_key: str = "base",
        easing: str = "standard",
        done: Callable[[], None] | None = None,
        start: float | None = None,
    ) -> Motion | None:
        target = max(0.0, min(1.0, float(target)))
        existing = self._motions.get(key)
        if self._multiplier == 0.0:
            if existing is not None:
                self._motions.pop(key, None)
            apply(target)
            if done is not None:
                done()
            self._stop_if_idle()
            return None
        duration_ms = int(MOTION.get(duration_key, MOTION.get("base", 180)) * self._multiplier)
        if duration_ms <= 0 or (existing is not None and abs(existing.current - target) < 0.0001):
            if existing is not None:
                self._motions.pop(key, None)
            apply(target)
            if done is not None:
                done()
            self._stop_if_idle()
            return None
        start = existing.current if existing is not None else (start if start is not None else 0.0)
        motion = Motion(
            key=key,
            start_value=start,
            end_value=target,
            duration_ms=duration_ms,
            easing=easing,
            apply=apply,
            done=done,
            started=(self._fake_ms or 0.0) if self._fake_ms is not None else self._clock() * 1000.0,
            current=start,
        )
        self._motions[key] = motion
        apply(start)
        if self._fake_ms is None and not self._timer.isActive():
            self._timer.start()
        return motion


    def animate_value(
        self,
        key: str,
        start: float,
        end: float,
        apply: Callable[[float], None],
        duration_key: str = "base",
        easing: str = "standard",
        done: Callable[[], None] | None = None,
    ) -> Motion | None:
        existing = self._motions.get(key)
        if self._multiplier == 0.0:
            if existing is not None:
                self._motions.pop(key, None)
            apply(end)
            if done is not None:
                done()
            self._stop_if_idle()
            return None
        duration_ms = int(MOTION.get(duration_key, MOTION.get("base", 180)) * self._multiplier)
        current = existing.current if existing is not None else float(start)
        if duration_ms <= 0 or abs(current - end) < 0.001:
            if existing is not None:
                self._motions.pop(key, None)
            apply(end)
            if done is not None:
                done()
            self._stop_if_idle()
            return None
        motion = Motion(
            key=key,
            start_value=current,
            end_value=float(end),
            duration_ms=duration_ms,
            easing=easing,
            apply=apply,
            done=done,
            started=(self._fake_ms or 0.0) if self._fake_ms is not None else self._clock() * 1000.0,
            current=current,
        )
        self._motions[key] = motion
        apply(current)
        if self._fake_ms is None and not self._timer.isActive():
            self._timer.start()
        return motion

    def stop(self, key: str, apply_final: bool = False) -> None:
        motion = self._motions.pop(key, None)
        if motion is not None and apply_final:
            motion.apply(motion.end_value)
        self._stop_if_idle()

    def finish(self, key: str) -> None:
        motion = self._motions.get(key)
        if motion is not None:
            self._motions.pop(key, None)
            motion.apply(motion.end_value)
            if motion.done is not None:
                motion.done()
        self._stop_if_idle()

    def finish_all(self) -> None:
        for motion in list(self._motions.values()):
            try:
                motion.apply(motion.end_value)
                if motion.done is not None:
                    motion.done()
            except RuntimeError:
                pass
        self._motions.clear()
        self._stop_if_idle()

    def _tick(self) -> None:
        if not self._motions:
            self._stop_if_idle()
            return
        now_ms = (self._fake_ms if self._fake_ms is not None else self._clock() * 1000.0)
        for key, motion in list(self._motions.items()):
            elapsed = now_ms - motion.started
            value = motion.value_at(elapsed)
            motion.current = value
            try:
                motion.apply(value)
                if elapsed >= motion.duration_ms:
                    self._motions.pop(key, None)
                    motion.apply(motion.end_value)
                    if motion.done is not None:
                        motion.done()
            except RuntimeError:
                self._motions.pop(key, None)
        self._stop_if_idle()

    def _stop_if_idle(self) -> None:
        if not self._motions and self._timer.isActive():
            self._timer.stop()


class SystemSettingFilter(QAbstractNativeEventFilter):
    """Listen for WM_SETTINGCHANGE without a polling timer."""

    def nativeEventFilter(self, event_type, message):
        if sys.platform == "win32" and event_type in (
            b"windows_generic_MSG", b"windows_dispatcher_MSG"
        ):
            try:
                import ctypes.wintypes
                msg = ctypes.wintypes.MSG.from_address(int(message))
                if msg.message == 0x001A:  # WM_SETTINGCHANGE
                    MotionService.instance().refresh_system()
            except Exception:
                pass
        return False, 0


def install_system_setting_filter() -> SystemSettingFilter | None:
    if sys.platform != "win32":
        return None
    try:
        from PySide6.QtCore import QAbstractEventDispatcher
        event_filter = SystemSettingFilter()
        dispatcher = QAbstractEventDispatcher.instance()
        if dispatcher is not None:
            dispatcher.installNativeEventFilter(event_filter)
            return event_filter
    except Exception:
        pass
    return None


def animations_enabled() -> bool:
    return MotionService.instance().multiplier > 0


def duration(key: str = "base") -> int:
    service = MotionService.instance()
    return int(MOTION.get(key, 150) * service.multiplier)
