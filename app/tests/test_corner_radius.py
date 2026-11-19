"""Measure rendered corner radii and compare with tokens (1x and 2x)."""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QImage, QPainter, QRegion  # noqa: E402
from PySide6.QtWidgets import QApplication, QFrame, QWidget  # noqa: E402

from ai_quiz_overlay.ui.design import components as C  # noqa: E402
from ai_quiz_overlay.ui.design.theme import RADIUS  # noqa: E402
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager  # noqa: E402


def measured_radius(widget, expected: float) -> tuple[float, float]:
    widget.show()
    app = QApplication.instance()
    app.processEvents()
    scale = widget.devicePixelRatioF() or 1.0
    image = QImage(int(widget.width() * scale), int(widget.height() * scale),
                   QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = QPainter()
    try:
        painter.begin(image)
        widget.ensurePolished()
        widget.render(painter, QPoint(0, 0), QRegion(), QWidget.RenderFlag.DrawChildren)
    finally:
        painter.end()
    widget.hide()
    width, height = image.width(), image.height()
    points = []
    for y in range(0, min(height, int(60 * scale))):
        for x in range(0, min(width, int(60 * scale))):
            if image.pixelColor(x, y).alpha() > 200:
                points.append((x, y))
                break
    limit_y = expected * 1.8 * scale
    points = [(x, y) for x, y in points if y <= limit_y]
    best_r, best_err = 0.0, float("inf")
    low = max(1.0, expected * scale - 6)
    high = expected * scale + 6
    step = 0.05
    r = low
    while r <= high:
        err = sum((math.hypot(x - r, y - r) - r) ** 2 for x, y in points)
        if err < best_err:
            best_r, best_err = r, err
        r += step
    return best_r, scale


def run_measure() -> dict:
    app = QApplication.instance() or QApplication([])
    ThemeManager(app, "light").apply()
    button = C.Button("发送", "primary")
    button.resize(120, 32)
    card = QFrame()
    card.setObjectName("Card")
    card.setStyleSheet(
        "QFrame#Card { background: #FFFFFF; border-radius: %dpx; }" % RADIUS["container"]
    )
    card.resize(420, 280)
    results = {}
    for name, widget, logical in (
        ("button", button, RADIUS["control"]),
        ("dialog", card, RADIUS["container"]),
    ):
        radius, scale = measured_radius(widget, logical)
        results[name] = {"radius_device": round(radius, 2), "scale": round(scale, 2),
                         "logical": round(radius / scale, 2), "token": logical}
    return results


class CornerRadiusTests(unittest.TestCase):
    def test_1x_measurements_match_tokens(self) -> None:
        results = run_measure()
        for name, data in results.items():
            self.assertLessEqual(abs(data["logical"] - data["token"]), 3.5,
                                 f"{name}: {data}")

    def test_2x_measurements_match_tokens(self) -> None:
        env = dict(os.environ)
        env["QT_SCALE_FACTOR"] = "2"
        env["QT_QPA_PLATFORM"] = "offscreen"
        completed = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "--emit"],
            capture_output=True, text=True, env=env, timeout=120,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr[-2000:])
        payload = json.loads(completed.stdout.strip().splitlines()[-1])
        for name, data in payload.items():
            self.assertGreaterEqual(data["scale"], 1.9, f"{name}: {data}")
            self.assertLessEqual(abs(data["logical"] - data["token"]), 3.5,
                                 f"{name}: {data}")


if __name__ == "__main__":
    if "--emit" in sys.argv:
        print(json.dumps(run_measure()))
    else:
        unittest.main()
