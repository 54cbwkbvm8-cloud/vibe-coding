"""Show the main window for a fixed duration to sample idle CPU."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--src", required=True)
parser.add_argument("--seconds", type=int, default=20)
args = parser.parse_args()
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_SCALE_FACTOR", "1")
sys.path.insert(0, args.src)

import time  # noqa: E402
from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from ai_quiz_overlay.services.conversation_store import ConversationStore  # noqa: E402
from ai_quiz_overlay.ui.main_window import MainWindow  # noqa: E402

app = QApplication([])
window = MainWindow(ConversationStore())
window.resize(1000, 720)
window.show()
state = {"start": None}

def begin_sample() -> None:
    state["start"] = time.process_time()

def end_sample() -> None:
    started = state["start"]
    if started is not None:
        elapsed = max(1.0, args.seconds - 3)
        used = time.process_time() - started
        print("IDLE_CPU_PERCENT=%.3f" % (used / elapsed * 100.0), flush=True)

QTimer.singleShot(3000, begin_sample)
QTimer.singleShot((args.seconds - 1) * 1000, end_sample)
QTimer.singleShot(args.seconds * 1000, app.quit)
app.exec()
window.close()
