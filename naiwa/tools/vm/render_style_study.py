"""Render palette and message-style A/B previews from production widgets."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))

from PySide6.QtGui import QFontDatabase  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from ai_quiz_overlay.config import AppConfig  # noqa: E402
from ai_quiz_overlay.services.conversation_store import ConversationStore  # noqa: E402
from ai_quiz_overlay.ui.design import theme  # noqa: E402
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager  # noqa: E402
from ai_quiz_overlay.ui.design.window import render_window_preview  # noqa: E402
from ai_quiz_overlay.ui.main_window import MainWindow  # noqa: E402

NEUTRAL = {
    "light": {
        "bg": "#EAEAEA", "surface": "#F8F8F8", "surfaceAlt": "#FFFFFF",
        "well": "#EFEFEF", "text": "#111111", "textMuted": "#5A5A5A",
        "textDisabled": "#767676", "border": "#D8D8D8",
        "borderStrong": "#BEBEBE", "borderSubtle": "#E4E4E4",
        "hover": "#EFEFEF", "pressed": "#E1E1E1",
    },
    "dark": {
        "bg": "#0E0E0E", "surface": "#181818", "surfaceAlt": "#222222",
        "well": "#141414", "text": "#F2F2F2", "textMuted": "#B8B8B8",
        "textDisabled": "#918A80", "border": "#333333",
        "borderStrong": "#4A4A4A", "borderSubtle": "#282828",
        "hover": "#2C2C2C", "pressed": "#363636",
    },
}


def set_palette(kind: str) -> None:
    if kind == "warm":
        return
    for mode, colors in NEUTRAL.items():
        theme.TOKENS[mode].update(colors)
        # Keep generated imports used by the rest of the UI in sync.
        try:
            from ai_quiz_overlay.ui.design import qss as qss_module
            qss_module.TOKENS[mode].update(colors)
        except Exception:
            pass


def add_turn(store, conversation, question: str, answer: str) -> None:
    conversation.session.begin_turn(question)
    conversation.session.complete_turn(answer)
    store.record_question(conversation, question)


LONG = """## 思路
先看判别式，再代入求根公式。

### 步骤
1. 写出系数：a=1，b=-3，c=2。
2. 计算 Δ = 1。
3. 代入公式得到两个根。

```python
import math
a, b, c = 1, -3, 2
delta = b * b - 4 * a * c
print((-b + math.sqrt(delta)) / (2 * a))
```

答案：x1=2，x2=1。"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--theme", choices=["light", "dark"], required=True)
    parser.add_argument("--scale", choices=["1", "2"], default="1")
    parser.add_argument("--palette", choices=["warm", "neutral", "both"], default="both")
    parser.add_argument("--message", choices=["A", "B"], default="B")
    args = parser.parse_args()
    os.environ["QT_SCALE_FACTOR"] = args.scale
    os.environ["QT_QPA_PLATFORM"] = os.environ.get("QT_QPA_PLATFORM", "offscreen")
    os.environ["NAIWA_MESSAGE_STYLE"] = args.message
    app = QApplication.instance() or QApplication([])
    for font in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc"):
        if Path(font).exists():
            QFontDatabase.addApplicationFont(font)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    palettes = ("warm", "neutral") if args.palette == "both" else (args.palette,)
    for palette in palettes:
        set_palette(palette)
        ThemeManager(app, args.theme).apply()
        store = ConversationStore()
        window = MainWindow(store)
        window.resize(1000, 720)
        window.set_theme_mode(args.theme)
        window.set_model("deepseek-flash")
        window.show()
        QApplication.processEvents()
        image = render_window_preview(window, args.theme)
        image.save(str(out / f"palette-{palette}-main-{args.theme}-{args.scale}x.png"))
        window.load_api_settings(AppConfig(theme=args.theme), "")
        window.show_settings_page()
        window.settings_panel._select_page(0)
        QApplication.processEvents()
        image = render_window_preview(window, args.theme)
        image.save(str(out / f"palette-{palette}-settings-{args.theme}-{args.scale}x.png"))
        window.hide()
        window.deleteLater()

    set_palette("warm")
    ThemeManager(app, args.theme).apply()
    store = ConversationStore()
    window = MainWindow(store)
    window.resize(1100, 760)
    window.set_theme_mode(args.theme)
    window.set_model("deepseek-flash")
    add_turn(store, store.active, "已知 a=1，b=-3，c=2，求方程的两个根。", LONG)
    window._apply_conversation(store.active.id)
    window.show()
    QApplication.processEvents()
    image = render_window_preview(window, args.theme)
    image.save(str(out / f"message-{args.message}-{args.theme}-{args.scale}x.png"))
    window.hide()
    window.deleteLater()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
