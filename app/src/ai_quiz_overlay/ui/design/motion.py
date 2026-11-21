"""Small motion helpers respecting the Windows animation preference."""

from __future__ import annotations

import ctypes
import os
import sys

from .theme import MOTION

SPI_GETCLIENTAREAANIMATION = 0x1042


def animations_enabled() -> bool:
    if os.environ.get("NAIWA_REDUCE_MOTION") == "1":
        return False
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


def duration(key: str = "normal") -> int:
    return int(MOTION.get(key, 150)) if animations_enabled() else 0
