"""Render the production main window in P4 states (offscreen evidence)."""

from __future__ import annotations

import argparse
import base64
import io
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QRect, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QImage, QPainter, QPen
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))

from ai_quiz_overlay.services.conversation_store import ConversationStore  # noqa: E402
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager  # noqa: E402
from ai_quiz_overlay.ui.design.window import render_window_preview  # noqa: E402
from ai_quiz_overlay.ui.main_window import MainWindow  # noqa: E402


def sample_image() -> str:
    image = QImage(180, 110, QImage.Format.Format_ARGB32)
    image.fill(QColor("#F7F7F7"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor("#B0B0B0"), 1))
    painter.drawRect(QRect(6, 6, 168, 98))
    painter.setPen(QColor("#333333"))
    font = QFont("Microsoft YaHei UI", 12)
    painter.setFont(font)
    painter.drawText(image.rect(), Qt.AlignmentFlag.AlignCenter, "屏幕截图示例")
    painter.end()
    buffer = QBuffer(QByteArray())
    buffer.open(QBuffer.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    payload = base64.b64encode(bytes(buffer.data())).decode("ascii")
    return "data:" + "image/png;base64," + payload


def new_window(store: ConversationStore, theme: str, size: tuple[int, int]) -> MainWindow:
    window = MainWindow(store)
    window.resize(*size)
    window.set_theme_mode(theme)
    window.set_model("deepseek-flash")
    window.sidebar.set_api(True)
    window._overlay_sidebar.set_api(True)
    window.set_pet_status("已连接")
    return window


def add_turn(store, conversation, question: str, answer: str) -> None:
    conversation.session.begin_turn(question)
    conversation.session.complete_turn(answer)
    store.record_question(conversation, question)


LONG_ANSWER = """## 思路
先判断判别式是否非负，再套求根公式。

### 步骤
1. 写出系数：a=1，b=-3，c=2。
2. 计算判别式：Δ = b² - 4ac = 1。
3. 代入求根公式，得到两个根。

```python
import math
a, b, c = 1, -3, 2
delta = b * b - 4 * a * c
x1 = (-b + math.sqrt(delta)) / (2 * a)
x2 = (-b - math.sqrt(delta)) / (2 * a)
print(x1, x2)
```

判别式：$\\Delta = b^2 - 4ac = 1$。

| 根 | 值 |
| --- | --- |
| x1 | 2 |
| x2 | 1 |

答案：x1=2，x2=1。"""


def build_state(name: str, theme: str):
    store = ConversationStore()
    if name in ("wide-empty", "narrow-empty"):
        window = new_window(store, theme, (1000, 720) if name == "wide-empty" else (680, 700))
        window.show()
        QApplication.processEvents()
        return window
    if name == "wide-sessions":
        window = new_window(store, theme, (1000, 720))
        for index in range(1, 13):
            conv = store.create("quiz")
            title = f"第 {index} 个会话：这是一条比较长的标题用于测试省略"
            add_turn(store, conv, title, f"第 {index} 个回答")
        store.set_active(store.conversations[5].id)
        window._apply_conversation(store.active.id)
        window.show()
        QApplication.processEvents()
        return window
    if name == "wide-long-answer":
        window = new_window(store, theme, (1000, 900))
        add_turn(store, store.active, "已知 a=1，b=-3，c=2，求方程的两个根。", LONG_ANSWER)
        window._apply_conversation(store.active.id)
        window.show()
        QApplication.processEvents()
        window.message_list.verticalScrollBar().setValue(0)
        return window
    if name == "wide-streaming":
        window = new_window(store, theme, (1000, 720))
        conv = store.active
        conv.session.begin_turn("请解释判别式的作用。")
        store.record_question(conv, "请解释判别式的作用。")
        window.message_list.add_user("请解释判别式的作用。")
        bubble = window.message_list.begin_response()
        bubble.append_chunk("判别式 Δ = b²-4ac 用来判断方程根的情况：\n\n- Δ>0：两个不相等实根\n- Δ=0：两个相等实根\n- Δ<0：没有实根")
        window._set_state("answering")
        window.input_bar.set_busy(True)
        window.show()
        QApplication.processEvents()
        return window
    if name == "wide-error":
        window = new_window(store, theme, (1000, 720))
        window.sidebar.set_api(False)
        window._overlay_sidebar.set_api(False)
        add_turn(store, store.active, "这道题怎么做？", "")
        store.active.session.clear()
        window.message_list.add_user("这道题怎么做？")
        window.message_list.add_error("尚未配置 API Key，请在设置里填写并保存。")
        window._set_state("error", "出错")
        window.show()
        QApplication.processEvents()
        return window
    if name == "wide-image":
        window = new_window(store, theme, (1000, 720))
        conv = store.active
        conv.session.begin_turn("请解答这张截图中的题目。", image_data_url=sample_image())
        conv.session.complete_turn("思路：先读题，再列式。\n\n步骤：根据截图中的条件代入公式。\n\n答案：x=2。")
        store.record_question(conv, "请解答这张截图中的题目。", has_image=True)
        window._apply_conversation(conv.id)
        window.show()
        QApplication.processEvents()
        return window
    if name == "narrow-overlay":
        window = new_window(store, theme, (680, 700))
        add_turn(store, store.active, "窄窗口下的会话", "回答")
        window._apply_conversation(store.active.id)
        window.show()
        QApplication.processEvents()
        window._open_sidebar_overlay()
        QApplication.processEvents()
        return window
    if name == "compact":
        window = new_window(store, theme, (460, 150))
        window.set_compact_mode(True)
        window.resize(460, 150)
        window._compact_bar.set_text("快速对话内容")
        window.show()
        QApplication.processEvents()
        window._compact_bar.input.setFocus()
        return window
    raise SystemExit(f"unknown state: {name}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", choices=["light", "dark"], required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--only", default="")
    args = parser.parse_args()
    app = QApplication.instance() or QApplication([])
    for font in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc"):
        if Path(font).exists():
            QFontDatabase.addApplicationFont(font)
    ThemeManager(app, args.theme).apply()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    states = [args.only] if args.only else [
        "wide-empty", "wide-sessions", "wide-long-answer", "wide-streaming",
        "wide-error", "wide-image", "narrow-empty", "narrow-overlay", "compact",
    ]
    for name in states:
        window = build_state(name, args.theme)
        image = render_window_preview(window, args.theme)
        target = out / f"{name}-{args.theme}.png"
        image.save(str(target))
        print("SAVED " + str(target), flush=True)
        window.hide()
        window.deleteLater()
        QApplication.processEvents()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
