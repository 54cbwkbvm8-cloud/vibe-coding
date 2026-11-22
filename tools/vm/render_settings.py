"""Render the P4 settings pages from the production SettingsPanel."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))

from ai_quiz_overlay.config import AppConfig  # noqa: E402
from ai_quiz_overlay.services.conversation_store import ConversationStore  # noqa: E402
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager  # noqa: E402
from ai_quiz_overlay.ui.design.motion import MotionService  # noqa: E402
from ai_quiz_overlay.ui.design.window import render_window_preview  # noqa: E402
from ai_quiz_overlay.ui.main_window import MainWindow  # noqa: E402
from ai_quiz_overlay.ui.settings_panel import TAB_LABELS  # noqa: E402

SLUGS = ("access", "hotkeys", "appearance", "recognition",
         "personalization", "pet", "persona")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", choices=["light", "dark"], required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--size", choices=["wide", "narrow"], default="wide")
    parser.add_argument("--only", default="")
    parser.add_argument("--direction", choices=["A", "B"], default="A")
    args = parser.parse_args()
    app = QApplication.instance() or QApplication([])
    for font in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc"):
        if Path(font).exists():
            QFontDatabase.addApplicationFont(font)
    if args.direction == "B":
        import os
        from ai_quiz_overlay.ui.design.qss import build_qss
        import ai_quiz_overlay.ui.main_window as main_window
        os.environ["NAIWA_PREVIEW_DIRECTION"] = "B"
        main_window.build_qss = lambda mode: build_qss(mode, "B")
    else:
        import os
        os.environ.pop("NAIWA_PREVIEW_DIRECTION", None)
    ThemeManager(app, args.theme).apply()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    width = 1100 if args.size == "wide" else 700
    pages = list(range(len(TAB_LABELS))) if not args.only else [
        SLUGS.index(args.only)
    ]
    for index in pages:
        window = MainWindow(ConversationStore())
        window.resize(width, 760)
        window.load_api_settings(AppConfig(theme=args.theme), None)
        window.show()
        QApplication.processEvents()
        window.show_settings_page()
        MotionService.instance().finish_all()
        QApplication.processEvents()
        window.settings_panel._select_page(index)
        MotionService.instance().finish_all()
        QApplication.processEvents()
        image = render_window_preview(window, args.theme)
        target = out / f"settings-{args.size}-{SLUGS[index]}-{args.theme}.png"
        image.save(str(target))
        print("SAVED " + str(target), flush=True)
        window.hide()
        window.deleteLater()
        QApplication.processEvents()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
