"""系统托盘图标和托盘菜单。"""

from __future__ import annotations

from PySide6.QtCore import QObject, QSize, Qt, Signal
from PySide6.QtGui import QAction, QColor, QCursor, QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from ..personalization_runtime import BrandRuntime, current_brand_runtime
from .brand_assets import load_app_icon
from .design.icons import line_icon
from .design.mode import widget_mode
from .design.theme import TOKENS


def _menu_plain(text: str) -> str:
    return text.replace("&", "&&")


class TrayController(QObject):
    """把托盘菜单动作转换成 Qt 信号。"""

    toggle_requested = Signal()
    show_requested = Signal()
    ball_visibility_requested = Signal()
    pet_visibility_requested = Signal()
    pet_menu_requested = Signal()
    about_requested = Signal()
    exit_requested = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        runtime = current_brand_runtime()
        self._tray = QSystemTrayIcon(
            load_app_icon(str(runtime.app_icon_path)),
            self,
        )
        self._tray.setToolTip(runtime.software_name)

        self._menu = QMenu()
        self._menu.setObjectName("TrayMenu")
        self._menu.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self._menu.setWindowFlag(Qt.WindowType.NoDropShadowWindowHint)
        self._menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._menu.aboutToShow.connect(self._refresh_menu_icons)
        self.show_action = self._menu.addAction(
            _menu_plain(f"显示{runtime.interface_name}")
        )
        self.ball_visibility_action = self._menu.addAction(
            "显示/隐藏悬浮球"
        )
        self.pet_visibility_action = QAction("显示/隐藏桌宠", self._menu)
        self.pet_visibility_action.setVisible(False)
        self.pet_menu_action = QAction("桌宠菜单", self._menu)
        self.pet_menu_action.setVisible(False)
        self.about_action = self._menu.addAction(
            _menu_plain(f"关于 {runtime.software_name}")
        )
        self._menu.addSeparator()
        self.exit_action = self._menu.addAction("退出")

        self.show_action.triggered.connect(
            lambda: self.show_requested.emit()
        )
        self.ball_visibility_action.triggered.connect(
            lambda: self.ball_visibility_requested.emit()
        )
        self.pet_visibility_action.triggered.connect(self._request_pet_visibility)
        self.pet_menu_action.triggered.connect(lambda: self.pet_menu_requested.emit())
        self.about_action.triggered.connect(
            lambda: self.about_requested.emit()
        )
        self.exit_action.triggered.connect(lambda: self.exit_requested.emit())
        self._tray.setContextMenu(self._menu)
        self._tray.activated.connect(self._on_activated)

    def _request_pet_visibility(self) -> None:
        # UI Automation invokes QAction without Qt's usual mouse/key menu-close path.
        self._menu.hide()
        self.pet_visibility_requested.emit()

    def _refresh_menu_icons(self) -> None:
        colors = TOKENS[widget_mode(self._menu)]
        for action, icon in (
            (self.show_action, "eye"),
            (self.ball_visibility_action, "paw"),
            (self.pet_visibility_action, "paw"),
            (self.pet_menu_action, "settings"),
            (self.about_action, "info"),
            (self.exit_action, "close"),
        ):
            role = "text" if action.isEnabled() else "textDisabled"
            rendered = line_icon(icon, QColor(colors[role]))
            # The stylesheet menu style scales its icon cell with the window.
            # Passing a 1x logical pixmap avoids scaling that cell twice.
            action.setIcon(QIcon(rendered.pixmap(QSize(18, 18), 1.0)))

    @property
    def is_available(self) -> bool:
        return QSystemTrayIcon.isSystemTrayAvailable()

    @property
    def is_visible(self) -> bool:
        try:
            return self._tray.isVisible()
        except RuntimeError:
            return False

    def show(self) -> None:
        self._tray.show()

    def apply_brand(self, runtime: BrandRuntime) -> None:
        self._tray.setIcon(load_app_icon(str(runtime.app_icon_path)))
        self._tray.setToolTip(runtime.software_name)
        self.show_action.setText(
            _menu_plain(f"显示{runtime.interface_name}")
        )
        self.about_action.setText(
            _menu_plain(f"关于 {runtime.software_name}")
        )

    def hide(self) -> None:
        self._tray.hide()

    def set_ball_visibility_enabled(self, enabled: bool) -> None:
        self.ball_visibility_action.setEnabled(enabled)
        self.ball_visibility_action.setToolTip(
            ""
            if enabled
            else "仅全局助手模式下可显示或隐藏悬浮球。"
        )

    def set_pet_control(self, connected: bool) -> None:
        if connected == self.pet_visibility_action.isVisible():
            return
        for action in (self.pet_visibility_action, self.pet_menu_action):
            if connected:
                self._menu.insertAction(self.about_action, action)
            else:
                self._menu.removeAction(action)
            action.setVisible(connected)
        self.ball_visibility_action.setVisible(not connected)

    def open_menu(self) -> None:
        self._menu.popup(QCursor.pos())

    def _on_activated(
        self,
        reason: QSystemTrayIcon.ActivationReason,
    ) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.toggle_requested.emit()
