"""Isolated browser-only shell for the official DeepSeek website.

This module intentionally has no page-reading or page-modifying calls. It
only supplies normal browser navigation and user-driven input.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import ctypes
from ctypes import wintypes
import json
import sys

from PySide6.QtCore import (
    QEvent,
    QPoint,
    QSize,
    Qt,
    QThread,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QCloseEvent,
    QDesktopServices,
    QGuiApplication,
    QPainter,
)
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMenu,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtWebEngineCore import (
    QWebEnginePage,
    QWebEngineProfile,
    QWebEngineSettings,
)
from PySide6.QtWebEngineWidgets import QWebEngineView

try:
    from PySide6.QtWebEngineCore import qWebEngineChromiumVersion
except ImportError:
    qWebEngineChromiumVersion = None

from ai_quiz_overlay.services.browser_policy import (
    OFFICIAL_BROWSER_URL,
    address_display,
    main_frame_action,
    popup_action,
)
from ai_quiz_overlay.ui.brand_assets import load_logo_icon
from ai_quiz_overlay.ui.design.components import AnimatedButton, LineIconButton, TextInput
from ai_quiz_overlay.ui.design.emphasis import PRESETS
from ai_quiz_overlay.ui.design.flat import paint_flat_surface
from ai_quiz_overlay.ui.design.motion import MotionService, install_system_setting_filter
from ai_quiz_overlay.ui.design.popup_motion import install_popup_motion
from ai_quiz_overlay.ui.design.theme import EMPHASIS, SPACE
from ai_quiz_overlay.ui.design.theme_manager import MODES, ThemeManager
from ai_quiz_overlay.win32.native_resize import NativeResizeFilter


HTLEFT = 10
HTRIGHT = 11
HTTOP = 12
HTTOPLEFT = 13
HTTOPRIGHT = 14
HTBOTTOM = 15
HTBOTTOMLEFT = 16
HTBOTTOMRIGHT = 17


def _event(payload: dict[str, object]) -> None:
    print(json.dumps(payload, ensure_ascii=True), flush=True)


class _BrowserPage(QWebEnginePage):
    external_navigation = Signal(str)
    popup_navigation = Signal(str)
    permission_requested = Signal()

    def __init__(self, profile, parent=None) -> None:
        super().__init__(profile, parent)
        self._popup_pages: list[QWebEnginePage] = []
        if hasattr(self, "permissionRequested"):
            self.permissionRequested.connect(self._deny_permission)
        if hasattr(self, "featurePermissionRequested"):
            self.featurePermissionRequested.connect(self._deny_feature)

    def _deny_permission(self, permission) -> None:
        try:
            permission.deny()
        except (RuntimeError, AttributeError):
            pass
        self.permission_requested.emit()

    def _deny_feature(self, origin, feature) -> None:
        try:
            self.setFeaturePermission(
                origin,
                feature,
                QWebEnginePage.PermissionPolicy.PermissionDeniedByUser,
            )
        except (RuntimeError, AttributeError):
            pass
        self.permission_requested.emit()

    def acceptNavigationRequest(
        self,
        url: QUrl,
        _navigation_type,
        is_main_frame: bool,
    ) -> bool:
        if not is_main_frame:
            return True
        action = main_frame_action(url.toString())
        if action == "internal":
            return True
        self.external_navigation.emit(url.toString())
        return False

    def createWindow(self, _window_type):
        popup = _PopupPage(self.profile(), self)
        self._popup_pages.append(popup)
        popup.url_requested.connect(self.popup_navigation.emit)
        popup.destroyed.connect(
            lambda _obj=None, p=popup: self._popup_pages.remove(p)
        )
        return popup


class _PopupPage(QWebEnginePage):
    url_requested = Signal(str)

    def acceptNavigationRequest(
        self,
        url: QUrl,
        _navigation_type,
        is_main_frame: bool,
    ) -> bool:
        if not is_main_frame:
            return True
        self.url_requested.emit(url.toString())
        return False


class _LineReader(QThread):
    command_ready = Signal(dict)

    def run(self) -> None:
        for line in sys.stdin:
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(message, dict):
                self.command_ready.emit(message)
                if message.get("command") == "shutdown":
                    return


class BrowserWindow(QWidget):
    return_requested = Signal()
    hidden_requested = Signal()
    risk_requested = Signal()
    voice_requested = Signal()

    def __init__(
        self,
        *,
        profile: QWebEngineProfile,
        interface_name: str,
        logo_path: str | None,
        opacity: float,
    ) -> None:
        super().__init__()
        self._profile = profile
        self._shutting_down = False
        self._opacity = max(0.2, min(1.0, opacity))
        self._drag_offset: QPoint | None = None
        self._resize_user32 = (
            ctypes.WinDLL("user32", use_last_error=True)
            if sys.platform == "win32"
            else None
        )
        self._native_resize_filter = None
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground,
            True,
        )
        self.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )
        self.setMinimumSize(720, 520)
        screen = QGuiApplication.screenAt(self.pos())
        screen = screen or QGuiApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            width = min(1100, max(720, available.width() - 48))
            height = min(800, max(520, available.height() - 48))
            self.resize(width, height)
            self.move(
                available.center().x() - width // 2,
                available.center().y() - height // 2,
            )
        else:
            self.resize(1100, 800)
        self.setWindowTitle(interface_name)
        self._interface_name = interface_name
        self._logo_path = logo_path
        self._build_ui()
        self._install_resize_filter()
        self._view.urlChanged.connect(self._url_changed)

    def open_official_page(self) -> None:
        self._view.load(QUrl(OFFICIAL_BROWSER_URL))

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        gutter = SPACE["md"]
        outer.setContentsMargins(gutter, gutter, gutter, gutter)
        outer.setSpacing(SPACE["sm"])

        title_row = QWidget()
        title_row.setObjectName("browserTitleRow")
        title_layout = QHBoxLayout(title_row)
        title_layout.setContentsMargins(6, 2, 6, 2)
        title_layout.setSpacing(6)

        logo = QLabel()
        logo.setFixedSize(30, 30)
        self._logo_label = logo
        self._update_logo()
        title_layout.addWidget(logo)
        title = QLabel(self._interface_name)
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setObjectName("groupTitle")
        self._title_label = title
        title_layout.addWidget(title, 1)
        risk_badge = AnimatedButton("实验性 · 非官方")
        risk_badge.setToolTip("点击重新阅读浏览器模式风险说明")
        risk_badge.clicked.connect(self.risk_requested.emit)
        title_layout.addWidget(risk_badge)
        return_button = AnimatedButton("返回软件")
        return_button.clicked.connect(self.return_requested.emit)
        title_layout.addWidget(return_button)
        minimize = LineIconButton("minimize", "最小化")
        minimize.clicked.connect(self.showMinimized)
        self._maximize_button = LineIconButton("expand", "最大化/还原")
        self._maximize_button.clicked.connect(self._toggle_maximized)
        hide = LineIconButton("tray", "隐藏到托盘")
        hide.clicked.connect(self.hidden_requested.emit)
        for button in (minimize, self._maximize_button, hide):
            title_layout.addWidget(button)
        title_row.installEventFilter(self)
        self._title_row = title_row
        outer.addWidget(title_row)

        toolbar = QWidget()
        toolbar.setObjectName("browserToolbar")
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(4, 0, 4, 4)
        toolbar_layout.setSpacing(4)
        back = LineIconButton("back", "后退")
        back.clicked.connect(lambda: self._view.back())
        forward = LineIconButton("forward", "前进")
        forward.clicked.connect(lambda: self._view.forward())
        reload_button = LineIconButton("reload", "刷新")
        reload_button.clicked.connect(lambda: self._view.reload())
        toolbar_layout.addWidget(back)
        toolbar_layout.addWidget(forward)
        toolbar_layout.addWidget(reload_button)
        self._address = TextInput()
        self._address.setReadOnly(True)
        self._address.setObjectName("browserAddress")
        toolbar_layout.addWidget(self._address, 1)
        self._voice_status = QLabel()
        self._voice_status.setProperty("muted", True)
        self._voice_status.setWordWrap(True)
        self._voice_status.hide()
        voice_button = AnimatedButton("语音转文字")
        voice_button.setToolTip("转写完成后只复制到剪贴板")
        voice_button.clicked.connect(self.voice_requested.emit)
        self._voice_button = voice_button
        toolbar_layout.addWidget(voice_button)
        outer.addWidget(toolbar)
        outer.addWidget(self._voice_status)

        content_frame = QWidget()
        content_frame.setObjectName("Card")
        self._content_frame = content_frame
        content_layout = QVBoxLayout(content_frame)
        inset = SPACE["md"]
        content_layout.setContentsMargins(inset, inset, inset, inset)
        content_layout.setSpacing(0)
        self._view = QWebEngineView()
        self._page = _BrowserPage(self._profile, self)
        self._view.setPage(self._page)
        settings = self._view.settings()
        settings.setAttribute(
            QWebEngineSettings.WebAttribute.JavascriptCanOpenWindows,
        True,
        )
        settings.setAttribute(
            QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard,
            False,
        )
        settings.setAttribute(
            QWebEngineSettings.WebAttribute.JavascriptCanPaste,
            False,
        )
        settings.setAttribute(
            QWebEngineSettings.WebAttribute.ScreenCaptureEnabled,
            False,
        )
        settings.setAttribute(
            QWebEngineSettings.WebAttribute.AllowWindowActivationFromJavaScript,
            False,
        )
        settings.setAttribute(
            QWebEngineSettings.WebAttribute.AllowRunningInsecureContent,
            False,
        )
        self._page.external_navigation.connect(self._open_external)
        self._page.popup_navigation.connect(self._open_popup)
        self._page.permission_requested.connect(
            lambda: _event({"event": "permission_denied"})
        )
        if hasattr(self._profile, "permissionRequested"):
            self._profile.permissionRequested.connect(
                self._deny_profile_permission
            )
        self._profile.downloadRequested.connect(self._reject_download)
        self._view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._view.customContextMenuRequested.connect(
            self._show_context_menu
        )
        content_layout.addWidget(self._view)
        outer.addWidget(content_frame, 1)

    def _deny_profile_permission(self, permission) -> None:
        try:
            permission.deny()
        except (RuntimeError, AttributeError):
            pass
        _event({"event": "permission_denied"})

    def _url_changed(self, url: QUrl) -> None:
        self._address.setText(address_display(url.toString()))

    def _open_external(self, url: str) -> None:
        QDesktopServices.openUrl(QUrl(url))
        _event({"event": "external_navigation"})

    def _open_popup(self, url: str) -> None:
        if popup_action(url) == "internal":
            self._view.load(QUrl(url))
        else:
            self._open_external(url)

    def _reject_download(self, download) -> None:
        try:
            download.cancel()
        except (RuntimeError, AttributeError):
            pass
        _event({"event": "download_rejected"})

    def _show_context_menu(self, position: QPoint) -> None:
        menu = QMenu(self)
        for label, action in (
            ("复制", QWebEnginePage.WebAction.Copy),
            ("粘贴", QWebEnginePage.WebAction.Paste),
            ("剪切", QWebEnginePage.WebAction.Cut),
            ("全选", QWebEnginePage.WebAction.SelectAll),
        ):
            menu_action = menu.addAction(label)
            menu_action.triggered.connect(
                lambda _checked=False, a=action: self._page.triggerAction(a)
            )
        menu.exec(self._view.mapToGlobal(position))

    def set_window_opacity(self, value: float) -> None:
        self._opacity = max(0.2, min(1.0, value))
        self.update()

    def set_brand(self, interface_name: str, logo_path: str | None) -> None:
        self._interface_name = interface_name
        self._logo_path = logo_path
        self.setWindowTitle(interface_name)
        self._title_label.setText(interface_name)
        self._update_logo()

    def _update_logo(self) -> None:
        try:
            icon = load_logo_icon(self._logo_path or "")
        except FileNotFoundError:
            icon = load_logo_icon()
        self._logo_label.setPixmap(icon.pixmap(QSize(28, 28), self.devicePixelRatioF()))

    def set_voice_state(self, state: str) -> None:
        listening = state == "listening"
        self._voice_status.setText("正在聆听…" if listening else "")
        self._voice_status.setVisible(listening)
        self._voice_button.setText(
            "停止聆听" if listening else "语音转文字"
        )

    def set_message(self, message: str) -> None:
        if not message:
            return
        self._voice_status.setText(message)
        self._voice_status.show()
        QTimer.singleShot(
            6000,
            lambda text=message: (
                self._voice_status.hide()
                if self._voice_status.text() == text
                else None
            ),
        )

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        paint_flat_surface(self, painter, self._opacity)

    def _toggle_maximized(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def changeEvent(self, event) -> None:
        if event.type() == QEvent.Type.WindowStateChange and hasattr(self, "_maximize_button"):
            self._maximize_button.kind = "compact" if self.isMaximized() else "expand"
            self._maximize_button.update()
        super().changeEvent(event)

    def eventFilter(self, watched, event) -> bool:
        if watched is self._title_row:
            if event.type() == QEvent.Type.MouseButtonPress:
                mouse = event
                if mouse.button() == Qt.MouseButton.LeftButton:
                    self._drag_offset = (
                        mouse.globalPosition().toPoint()
                        - self.frameGeometry().topLeft()
                    )
                    return True
            elif event.type() == QEvent.Type.MouseMove:
                mouse = event
                if (
                    self._drag_offset is not None
                    and mouse.buttons() & Qt.MouseButton.LeftButton
                ):
                    self.move(
                        mouse.globalPosition().toPoint() - self._drag_offset
                    )
                    return True
            elif event.type() == QEvent.Type.MouseButtonRelease:
                if event.button() == Qt.MouseButton.LeftButton:
                    self._drag_offset = None
                    return True
        return super().eventFilter(watched, event)

    def _install_resize_filter(self) -> None:
        if self._resize_user32 is None:
            return
        app = QApplication.instance()
        if app is None:
            return
        self._native_resize_filter = NativeResizeFilter(
            int(self.winId()),
            self._native_hit_test,
        )
        app.installNativeEventFilter(self._native_resize_filter)

    def _native_hit_test(self, global_position: QPoint) -> int:
        if self._resize_user32 is None:
            return 0
        native = wintypes.RECT()
        if not self._resize_user32.GetWindowRect(
            wintypes.HWND(int(self.winId())),
            ctypes.byref(native),
        ):
            return 0
        width = max(1, native.right - native.left)
        height = max(1, native.bottom - native.top)
        local = QPoint(
            min(
                self.width() - 1,
                max(0, round(
                    (global_position.x() - native.left)
                    * self.width()
                    / width
                )),
            ),
            min(
                self.height() - 1,
                max(0, round(
                    (global_position.y() - native.top)
                    * self.height()
                    / height
                )),
            ),
        )
        return self._resize_hit_test_local(local)

    def _resize_hit_test_local(self, position: QPoint) -> int:
        x, y = position.x(), position.y()
        width, height = self.width(), self.height()
        border = 8
        corner = 18
        left, right = x < border, x >= width - border
        top, bottom = y < border, y >= height - border
        if x < corner and y < corner:
            return HTTOPLEFT
        if x >= width - corner and y < corner:
            return HTTOPRIGHT
        if x < corner and y >= height - corner:
            return HTBOTTOMLEFT
        if x >= width - corner and y >= height - corner:
            return HTBOTTOMRIGHT
        if left:
            return HTLEFT
        if right:
            return HTRIGHT
        if top:
            return HTTOP
        if bottom:
            return HTBOTTOM
        return 0

    def shutdown(self) -> None:
        self._shutting_down = True
        self.close()

    def closeEvent(self, event: QCloseEvent) -> None:
        if not self._shutting_down:
            self.hidden_requested.emit()
            self.hide()
            event.ignore()
            return
        if self._native_resize_filter is not None:
            app = QApplication.instance()
            if app is not None:
                app.removeNativeEventFilter(self._native_resize_filter)
            self._native_resize_filter = None
        _event({"event": "browser_closed"})
        super().closeEvent(event)


def run_browser() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile-dir", type=Path, required=True)
    parser.add_argument("--interface-name", default="超级奶蛙助手")
    parser.add_argument("--logo-path", default="")
    parser.add_argument("--opacity", type=float, default=1.0)
    parser.add_argument("--theme", choices=MODES, default="system")
    parser.add_argument("--control-emphasis", choices=PRESETS, default=EMPHASIS["preset"])
    parser.add_argument("--motion-mode", choices=("system", "on", "off"), default="system")
    args, _ = parser.parse_known_args()
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    install_popup_motion(app)
    theme = ThemeManager(app, args.theme)
    theme.set_emphasis(args.control_emphasis)
    theme.apply()
    MotionService.instance().set_mode(args.motion_mode)
    animation_filter = install_system_setting_filter()
    profile = QWebEngineProfile("official-browser", app)
    profile.setPersistentStoragePath(str(args.profile_dir))
    profile.setCachePath(str(args.profile_dir / "cache"))
    profile.setPersistentCookiesPolicy(
        QWebEngineProfile.PersistentCookiesPolicy.AllowPersistentCookies
    )
    window = BrowserWindow(
        profile=profile,
        interface_name=args.interface_name,
        logo_path=args.logo_path or None,
        opacity=args.opacity,
    )
    reader = _LineReader()

    def show_window() -> None:
        window.setWindowState(window.windowState() & ~Qt.WindowState.WindowMinimized)
        window.show()
        window.raise_()
        window.activateWindow()

    def command(payload: dict) -> None:
        command_name = payload.get("command")
        if command_name == "show":
            show_window()
        elif command_name == "hide":
            window.hide()
        elif command_name == "toggle":
            if window.isVisible():
                window.hide()
            else:
                show_window()
        elif command_name == "set_opacity":
            window.set_window_opacity(float(payload.get("value", 1.0)))
        elif command_name == "set_appearance":
            theme.set_emphasis(payload.get("control_emphasis", EMPHASIS["preset"]))
            theme.set_mode(payload.get("theme", "system"))
            MotionService.instance().set_mode(payload.get("motion_mode", "system"))
            window.update()
        elif command_name == "set_voice_state":
            window.set_voice_state(str(payload.get("state", "")))
        elif command_name == "set_message":
            window.set_message(str(payload.get("message", "")))
        elif command_name == "set_brand":
            window.set_brand(
                str(payload.get("interface_name", "超级奶蛙助手")),
                str(payload.get("logo_path", "")) or None,
            )
    def shutdown() -> None:
        window.shutdown()
        app.quit()

    reader.command_ready.connect(command)
    reader.finished.connect(shutdown)
    window.return_requested.connect(
        lambda: (_event({"event": "return_to_main"}))
    )
    window.hidden_requested.connect(
        lambda: (_event({"event": "hidden_to_tray"}))
    )
    window.risk_requested.connect(
        lambda: (_event({"event": "risk_requested"}))
    )
    window.voice_requested.connect(
        lambda: (_event({"event": "voice_requested"}))
    )
    window.show()
    window.open_official_page()
    reader.start()
    chromium_version = ""
    if qWebEngineChromiumVersion is not None:
        try:
            chromium_version = qWebEngineChromiumVersion()
        except (AttributeError, RuntimeError):
            chromium_version = ""
    _event(
        {
            "event": "browser_ready",
            "chromium_version": chromium_version,
        }
    )
    result = app.exec()
    if animation_filter is not None:
        app.eventDispatcher().removeNativeEventFilter(animation_filter)
    return result


def self_check() -> int:
    app = QApplication([])
    app.setStyle("Fusion")
    ThemeManager(app, "light").apply()
    profile = QWebEngineProfile(app)
    window = BrowserWindow(
        profile=profile, interface_name="超级奶蛙助手", logo_path=None, opacity=1.0,
    )
    app.processEvents()
    window.shutdown()
    _event({"status": "self_check", "ok": True})
    return 0
