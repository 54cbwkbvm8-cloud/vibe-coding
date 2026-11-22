"""0.98 -> 1 window scale, interruptible through MotionService."""

from __future__ import annotations

from PySide6.QtCore import QRect

from .motion import MotionService


def animate_window_scale(widget) -> None:
    base = getattr(widget, "_window_scale_base", None)
    if base is None:
        base = widget.geometry()
        widget._window_scale_base = base
    start = QRect(
        base.center().x() - round(base.width() * 0.49),
        base.center().y() - round(base.height() * 0.49),
        round(base.width() * 0.98),
        round(base.height() * 0.98),
    )
    if not start.isValid():
        return
    widget.setGeometry(start)

    def apply(value: float) -> None:
        widget.setGeometry(
            base.center().x() - round(base.width() * value / 2),
            base.center().y() - round(base.height() * value / 2),
            round(base.width() * value),
            round(base.height() * value),
        )

    MotionService.instance().animate(
        "window-scale", 1.0, apply, duration_key="fast",
        easing="enter", start=0.98,
        done=lambda: (widget.setGeometry(base),
                      setattr(widget, "_window_scale_base", None)),
    )
