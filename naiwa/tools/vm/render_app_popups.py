"""Capture application popup widgets and exercise their real Qt actions."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

from PySide6.QtCore import QPoint, QTimer, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication, QWidget

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))

from ai_quiz_overlay.ui.design.motion import MotionService
from ai_quiz_overlay.ui.design.scrim import ModalScrim
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager
from ai_quiz_overlay.ui.message_dialog import MessageDialog
from ai_quiz_overlay.ui.tray_controller import TrayController


def save(widget: QWidget, path: Path) -> None:
    if not QTest.qWaitForWindowExposed(widget):
        raise RuntimeError(f"Widget not exposed: {path.name}")
    pixmap = widget.grab()
    if not pixmap.save(str(path)):
        raise RuntimeError(f"Cannot save popup: {path.name}")
    print(f"PASS {path.name} DPR={pixmap.devicePixelRatio():g}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", choices=("light", "dark"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    app.setStyle("Fusion")
    app.setQuitOnLastWindowClosed(False)
    ThemeManager(app, args.theme).apply()
    MotionService.instance().set_mode("off")

    tray = TrayController()
    if not tray.is_available:
        raise RuntimeError("Windows tray unavailable in this session")
    tray.show()
    if not tray.is_visible:
        raise RuntimeError("Cannot register the tray icon")
    menu = tray._tray.contextMenu()
    exited = QSignalSpy(tray.exit_requested)
    shown = QSignalSpy(tray.show_requested)
    anchor = app.primaryScreen().availableGeometry().center() + QPoint(40, 0)
    for signal, action in ((shown, tray.show_action), (exited, tray.exit_action)):
        menu.popup(anchor)
        save(menu, args.out / "tray.png")
        QTest.mouseClick(menu, Qt.MouseButton.LeftButton,
                         pos=menu.actionGeometry(action).center())
        if signal.count() != 1 or menu.isVisible():
            raise RuntimeError("Tray item did not dispatch or close the menu")
    tray.hide()

    samples = (
        ("info", MessageDialog.Icon.Information, "屏幕识别隐私说明",
         "一键屏幕识别会把当前屏幕截图发送给 DeepSeek。",
         "截图只在本次识别期间保存在内存中。"),
        ("warning", MessageDialog.Icon.Warning, "切换会停止当前回答",
         "切换模式会停止当前回答，并放弃本轮未完成的内容。",
         "是否继续切换？"),
        ("error", MessageDialog.Icon.Critical, "程序错误", "操作未能完成。",
         "请检查输入和设置后再试。"),
    )
    for name, kind, title, text, details in samples:
        dialog = MessageDialog()
        dialog.setIcon(kind)
        dialog.setWindowTitle(title)
        dialog.setText(text)
        dialog.setInformativeText(details)
        if kind == MessageDialog.Icon.Warning:
            accepted = dialog.addButton("继续切换", MessageDialog.ButtonRole.AcceptRole)
            dialog.addButton("取消切换", MessageDialog.ButtonRole.RejectRole)
            dialog.setDefaultButton(accepted)
        else:
            dialog.setStandardButtons(MessageDialog.StandardButton.Ok)
        dialog.show()
        save(dialog, args.out / f"dialog-{name}.png")
        QTest.keyClick(dialog, Qt.Key.Key_Return)
        if dialog.result() != MessageDialog.DialogCode.Accepted:
            raise RuntimeError("Default dialog button was not activated")
        dialog.deleteLater()
    parent = QWidget()
    parent.setObjectName("Root")
    parent.resize(640, 380)
    parent.show()
    dialog = MessageDialog(parent)
    dialog.setWindowTitle("切换会停止当前回答")
    dialog.setIcon(MessageDialog.Icon.Warning)
    dialog.setText("切换模式会停止当前回答。")
    dialog.setInformativeText("是否继续切换？")
    dialog.setStandardButtons(MessageDialog.StandardButton.Ok)
    masks = []

    def capture_scrim() -> None:
        scrim = parent.findChild(ModalScrim)
        masks.append(scrim is not None and scrim.isVisible())
        background = parent.grab()
        foreground = dialog.grab()
        composite = QPixmap(background)
        painter = QPainter(composite)
        painter.drawPixmap(
            (parent.width() - dialog.width()) // 2,
            (parent.height() - dialog.height()) // 2,
            foreground,
        )
        painter.end()
        masks.append(composite.save(str(args.out / "dialog-scrim.png")))
        QTest.keyClick(dialog, Qt.Key.Key_Escape)

    QTimer.singleShot(0, capture_scrim)
    result = dialog.exec()
    scrim = parent.findChild(ModalScrim)
    if masks != [True, True] or (scrim is not None and scrim.isVisible()):
        raise RuntimeError("Dialog scrim lifecycle failed")
    if result != MessageDialog.DialogCode.Rejected:
        raise RuntimeError("Escape did not reject the modal")
    print(f"PASS dialog-scrim.png DPR={parent.devicePixelRatioF():g}")
    parent.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
