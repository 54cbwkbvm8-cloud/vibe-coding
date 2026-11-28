"""Render the isolated browser chrome with synthetic content and no network."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

from PySide6.QtCore import QEvent, Qt
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWidgets import QApplication, QLabel

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "app" / "src"), str(ROOT / "app" / "component")]

from ai_quiz_overlay.ui.design.components import AnimatedButton, LineIconButton
from ai_quiz_overlay.ui.design.motion import MotionService
from ai_quiz_overlay.ui.design.theme import TOKENS
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager
from official_web_browser_host import BrowserWindow


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", choices=("light", "dark"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    app = QApplication([])
    app.setStyle("Fusion")
    ThemeManager(app, args.theme).apply()
    MotionService.instance().set_mode("off")
    profile = QWebEngineProfile(app)
    window = BrowserWindow(
        profile=profile, interface_name="超级奶蛙助手", logo_path=None, opacity=1.0,
    )
    colors = TOKENS[args.theme]
    content = f"""
    <html lang="zh"><meta charset="utf-8"><body style="margin:0;background:{colors['bg']};
      color:{colors['text']};font:16px 'Microsoft YaHei UI',sans-serif">
    <main style="max-width:560px;margin:72px auto;padding:24px">
      <h1 style="font-size:22px">浏览器壳预览</h1>
      <p>这里用合成页面展示浏览器边框和工具栏。</p>
    </main></body></html>
    """
    window._view.setPage(QWebEnginePage(profile, window))
    loaded = QSignalSpy(window._view.loadFinished)
    window._view.setHtml(content)
    if loaded.count() == 0 and not loaded.wait(10000):
        raise RuntimeError("Synthetic browser page did not load")
    if not loaded.at(0)[0]:
        raise RuntimeError("Synthetic browser page failed to render")
    window._address.setText("chat.deepseek.com/")
    window.resize(840, 540)
    window.show()
    if not QTest.qWaitForWindowExposed(window):
        raise RuntimeError("Browser shell was not exposed")
    returned = QSignalSpy(window.return_requested)
    hidden = QSignalSpy(window.hidden_requested)
    voice = QSignalSpy(window.voice_requested)
    buttons = {button.text(): button for button in window.findChildren(AnimatedButton)}
    QTest.keyClick(buttons["返回软件"], Qt.Key.Key_Space)
    QTest.mouseClick(buttons["语音转文字"], Qt.MouseButton.LeftButton)
    if returned.count() != 1 or voice.count() != 1:
        raise RuntimeError("Browser chrome actions did not fire")
    window.set_voice_state("listening")
    if buttons["语音转文字"].text() != "停止聆听":
        raise RuntimeError("Browser listening state was not visible")
    app.processEvents()
    # Qt widget capture omits Chromium's compositor texture. The fixture is
    # rendered separately from the actual browser chrome for the preview.
    fixture = QLabel(
        "<h2>浏览器壳预览</h2><p>这里用合成页面展示浏览器边框和工具栏。</p>",
        window._content_frame,
    )
    fixture.setAlignment(Qt.AlignmentFlag.AlignCenter)
    fixture.setStyleSheet(f"background: {colors['bg']}; color: {colors['text']};")
    fixture.setGeometry(window._view.geometry())
    fixture.show()
    fixture.raise_()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    frame = window.grab()
    if not frame.save(str(args.out)):
        raise RuntimeError("Browser chrome screenshot was not saved")
    print(f"PASS browser shell {args.theme} DPR={frame.devicePixelRatio():g}")
    hide = next(button for button in window.findChildren(LineIconButton)
                if button.kind == "tray")
    QTest.mouseClick(hide, Qt.MouseButton.LeftButton)
    if hidden.count() != 1:
        raise RuntimeError("Browser tray action did not fire")
    window.shutdown()
    window.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
