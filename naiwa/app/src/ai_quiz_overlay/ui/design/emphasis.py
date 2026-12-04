"""Runtime switching between the three soft-control emphasis presets.

The generated ``theme.TOKENS`` always starts at ``EMPHASIS["preset"]``.
Custom-painted widgets read those dicts while painting, so updating them in
place is enough for the whole window to switch without a restart.
"""

from __future__ import annotations

from . import theme

PRESETS = tuple(theme.EMPHASIS["presets"])
_current = theme.EMPHASIS["preset"]


def current() -> str:
    return _current


def apply(preset: str) -> bool:
    """Merge one preset into the live token tables.

    Returns ``True`` when the preset changed; unknown names are ignored so a
    stale config value can never brick the palette.
    """

    global _current
    values = theme.EMPHASIS["presets"].get(preset)
    if values is None or preset == _current:
        return False
    for mode in ("light", "dark"):
        theme.TOKENS[mode].update(values[mode])
    _current = preset
    return True