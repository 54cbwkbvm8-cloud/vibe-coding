"""The single radius rule used by every painted surface.

``tokens.json`` exposes exactly one radius token, ``base``. Every element uses
it, except elements whose painted thickness is smaller than ``2 * base``: a
radius can never exceed half of the shorter side, so those are capped at
``min(base, shorter_side // 2)``. No surface may define its own radius.
"""

from __future__ import annotations

from .theme import RADIUS

BASE_RADIUS = int(RADIUS["base"])


def radius_for_size(width: float, height: float) -> int:
    """Radius for a painted box; capped by half of its shorter side."""
    shorter = int(min(width, height))
    if shorter <= 0:
        return 0
    return min(BASE_RADIUS, shorter // 2)


def radius_for_height(height: float) -> int:
    """Radius when only the painted height is relevant (horizontal bars)."""
    return radius_for_size(height, height)

def inner_radius(outer: int, padding: int) -> int:
    """Nested radius: outer radius minus padding, never negative."""
    return max(0, int(outer) - max(0, int(padding)))
