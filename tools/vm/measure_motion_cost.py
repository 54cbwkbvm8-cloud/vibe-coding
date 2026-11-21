"""Offscreen motion-frame render cost (VM ARM64 reference only)."""

from __future__ import annotations

import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))

from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget  # noqa: E402

from ai_quiz_overlay.services.conversation_store import ConversationStore  # noqa: E402
from ai_quiz_overlay.ui.design import components as C  # noqa: E402
from ai_quiz_overlay.ui.design.motion import MotionService  # noqa: E402
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager  # noqa: E402
from ai_quiz_overlay.ui.main_window import MainWindow  # noqa: E402


def host(widget, w, h):
    frame = QWidget(); frame.setObjectName("Root")
    layout = QVBoxLayout(frame); layout.setContentsMargins(12, 12, 12, 12)
    layout.addWidget(widget); frame.resize(w, h); frame.show(); return frame


def measure(widget, name, start, advance=15, frames=24):
    times = []
    service = MotionService.instance()
    widget.grab()
    for _ in range(frames):
        t0 = time.perf_counter()
        widget.grab()
        times.append((time.perf_counter() - t0) * 1000)
        service.advance(advance)
    service.finish_all()
    return name, times


def main() -> int:
    app = QApplication.instance() or QApplication([])
    ThemeManager(app, "light").apply()
    service = MotionService.instance()
    service.set_mode("on"); service.use_test_clock(True)
    out = []
    switch = C.Switch(False); h = host(switch, 180, 64); switch.setChecked(True)
    out.append(measure(h, "switch", 0))
    seg = C.Segmented(["浅色", "深色", "跟随系统"]); h = host(seg, 460, 80)
    seg._group.button(2).click(); out.append(measure(h, "segmented", 0))
    win = MainWindow(ConversationStore()); win.resize(1100, 760); win.show(); win.show_settings_page()
    QApplication.processEvents(); win.settings_panel._select_page(3)
    out.append(measure(win, "settings-nav", 0))
    win.hide()
    for name, times in out:
        ordered = sorted(times)
        p95 = ordered[max(0, int(len(ordered) * 0.95) - 1)]
        print(f"{name} mean={statistics.mean(times):.2f}ms p95={p95:.2f}ms max={max(times):.2f}ms")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
