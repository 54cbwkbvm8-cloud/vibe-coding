"""无边框聊天悬浮窗、DeepSeek 流式状态和窗口内设置页。"""

from __future__ import annotations

import os

import ctypes
from ctypes import wintypes

from PySide6.QtCore import (
    QEvent,
    QPoint,
    QRect,
    QRectF,
    QSize,
    QThread,
    Qt,
    QTimer,
    Signal,
    Slot,
)
from PySide6.QtGui import (
    QCloseEvent,
    QColor,
    QGuiApplication,
    QHideEvent,
    QKeySequence,
    QPainter,
    QPaintEvent,
    QPainterPath,
    QPen,
    QPixmap,
    QShortcut,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QLayout,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..config import AppConfig, WindowGeometry
from ..platform_support import IS_WINDOWS
from ..personalization_runtime import BrandRuntime, current_brand_runtime
from ..services.attachment_session import CONSENT_VERSION, compose_prompt
from ..services.deepseek_pricing import estimate_input_cost
from ..services.conversation_store import ConversationStore
from ..services.chat_provider import (
    ChatRequest,
    ProviderUnavailableError,
)
from ..services.image_payload import ImagePayloadError, image_to_data_url
from ..services.persona import apply_persona, record_answer_structure
from ..services.provider_registry import create_chat_provider
from ..services.provider_worker import ProviderChatWorker
from ..services.window_geometry import restore_window_rect
from ..theme import THEME, clamp_glass_opacity, readability_scrim_alpha
from .design import emphasis
from ..win32.acrylic import (
    acrylic_availability,
    apply_acrylic_material,
    current_windows_build,
)
from ..win32.native_resize import (
    NativeResizeFilter,
)
from ..win32.session_lock import SessionLockFilter
from ..win32.topmost import TopmostError, apply_topmost, remove_topmost
from ..win32.window_style import WindowStyleError, set_no_activate
from .brand_assets import (
    load_app_icon,
    naiwa_avatar_pixmap,
    title_logo_pixmap,
    user_avatar_pixmap,
)
from .chat.backdrop import RoundedScrim, SettingsNavBackdrop, SidebarBackdrop
from .chat.chrome import ChromeOverlay
from .chat.input_bar import ChatInputBar
from .chat.attachment_manager import AttachmentManager
from .chat.attachment_ui import AttachmentConsentDialog, DropOverlay
from .chat.message_view import ChatMessageList
from .chat.sidebar import SidebarContent
from .chat.top_bar import ChatTopBar
from .design.qss import build_palette, build_qss
from .design.snapshot import SnapshotOverlay
from .design.window_scale import animate_window_scale
from .design.focus import install_input_focus_filter
from .design.motion import (
    MotionService,
    install_system_setting_filter,
)
from .design.theme import TOKENS
from .design.window import window_path
from .personalized_background import GlassSurfaceRenderer
from .settings_panel import SettingsPanel, SettingsValues


SIDEBAR_BREAKPOINT = 732

HTLEFT = 10
HTRIGHT = 11
HTTOP = 12
HTTOPLEFT = 13
HTTOPRIGHT = 14
HTBOTTOM = 15
HTBOTTOMLEFT = 16
HTBOTTOMRIGHT = 17


ThemeFadeOverlay = SnapshotOverlay


class MainWindow(QWidget):
    """协调界面、对话历史和工作线程，不直接持久化 API Key。"""

    settings_requested = Signal()
    screenshot_requested = Signal()
    settings_save_requested = Signal()
    shutdown_complete = Signal()
    compact_mode_changed = Signal(bool)
    hotkey_recording_started = Signal()
    hotkey_recording_finished = Signal()
    settings_back_requested = Signal()
    attachment_consent_granted = Signal()
    attachment_consent_revoked = Signal()
    theme_applied = Signal(str)
    assistant_ball_size_preview = Signal(int)
    screen_consent_revoked = Signal()
    voice_consent_revoked = Signal()
    voice_model_download_requested = Signal()
    voice_model_import_requested = Signal()
    session_locked = Signal()
    personalization_preview = Signal(object)
    background_select_requested = Signal()
    icon_select_requested = Signal(str)
    backgrounds_icons_same_requested = Signal()
    reset_personalization_requested = Signal(str)
    create_shortcut_requested = Signal()
    delete_shortcut_requested = Signal()
    official_risk_requested = Signal()
    official_login_requested = Signal()
    official_component_import_zip_requested = Signal()
    official_component_import_folder_requested = Signal()
    official_consent_revoked = Signal()
    browser_mode_requested = Signal()
    browser_risk_requested = Signal()
    browser_consent_revoked = Signal()
    browser_screen_consent_revoked = Signal()
    browser_voice_consent_revoked = Signal()
    access_method_requested = Signal(str)
    voice_input_requested = Signal()

    def __init__(self, session_store: ConversationStore | None = None) -> None:
        super().__init__()
        self._thread: QThread | None = None
        self._worker: ProviderChatWorker | None = None
        self.session_store = session_store or ConversationStore()
        self.session_store.add_listener(self._on_conversations_changed)
        self._api_config: AppConfig | None = None
        self._api_key: str | None = None
        self._pending_question = ""
        self._active_screen_recognition = False
        self._stream_kind = ""
        self._stream_message = ""
        self._closing_after_stop = False
        self._after_stop_callback = None
        self._allow_close = False
        self._no_focus_mode = False
        self._temporary_input_focus = False
        self._glass_opacity = 1.0
        self._acrylic_requested = True
        self._acrylic_active = False
        self._acrylic_reason = ""
        self._compact_mode = False
        self._compact_transition = None
        self._sidebar_target_width = None
        self._expanded_size = QSize(980, 700)
        self._glass_cache: QPixmap | None = None
        self._glass_cache_key: tuple | None = None
        self._brand_runtime = current_brand_runtime()
        self._background_renderer = GlassSurfaceRenderer(self)
        self._background_renderer.configure(self._brand_runtime)
        self._background_renderer.changed.connect(self.update)
        self._resize_user32 = (
            ctypes.WinDLL("user32", use_last_error=True)
            if IS_WINDOWS
            else None
        )
        if self._resize_user32 is not None:
            self._resize_user32.GetWindowRect.argtypes = [
                wintypes.HWND,
                ctypes.POINTER(wintypes.RECT),
            ]

        self.setObjectName("mainWindow")
        self.setWindowTitle(self._brand_runtime.software_name)
        self.setWindowIcon(
            load_app_icon(str(self._brand_runtime.app_icon_path))
        )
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
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.resize(980, 700)
        self._theme_mode = "light"
        self._theme_setting = "system"
        self._motion_filter = install_system_setting_filter()
        app = QApplication.instance()
        if app is not None:
            install_input_focus_filter(app)
        self.setStyleSheet(build_qss(self._theme_mode))
        hints = QGuiApplication.styleHints()
        try:
            hints.colorSchemeChanged.connect(self._system_theme_changed)
        except AttributeError:
            pass

        self._topmost_timer = QTimer(self)
        self._topmost_timer.setInterval(1500)
        self._topmost_timer.timeout.connect(self._apply_topmost)

        self._build_ui()
        self._apply_readability_opacity(1.0)
        self._expanded_minimum_size = self._derive_expanded_minimum_size()
        self.setMinimumSize(self._expanded_minimum_size)
        self._connect_signals()
        self.apply_brand(self._brand_runtime)
        self._native_resize_filter = NativeResizeFilter(
            int(self.winId()),
            self._native_resize_hit_test,
        )
        self._session_lock_filter = SessionLockFilter(
            int(self.winId()),
            self.session_locked.emit,
        )
        app = QApplication.instance()
        if app is not None:
            app.installNativeEventFilter(self._native_resize_filter)
            app.installNativeEventFilter(self._session_lock_filter)
            app_ref = app
            filter_ref = self._native_resize_filter
            session_filter_ref = self._session_lock_filter
            self.destroyed.connect(
                lambda: (
                    app_ref.removeNativeEventFilter(filter_ref),
                    session_filter_ref.close(),
                    app_ref.removeNativeEventFilter(session_filter_ref),
                )
            )

    @property
    def conversation(self):
        return self.session_store.active

    @property
    def _chat_session(self):
        return self.conversation.session

    def _on_conversations_changed(self) -> None:
        handler = getattr(self, "_refresh_conversations_ui", None)
        if handler is not None:
            handler()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(0)
        self._root_layout = root

        self._sidebar_backdrop = SidebarBackdrop(self)
        self._sidebar_backdrop.setGeometry(0, 0, 272, self.height())
        self._sidebar_backdrop.lower()

        self._body = QWidget()
        self._body.setObjectName("ChatBody")
        body = QHBoxLayout(self._body)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self._sidebar_viewport = QWidget(self._body)
        sidebar_layout = QVBoxLayout(self._sidebar_viewport)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        self.sidebar = SidebarContent(self.session_store, self._sidebar_viewport)
        sidebar_layout.addWidget(self.sidebar, 1, Qt.AlignmentFlag.AlignLeft)
        body.addWidget(self._sidebar_viewport)
        self._settings_nav_host = QWidget()
        self._settings_nav_host.setObjectName("SettingsNavHost")
        self._settings_nav_host.setFixedWidth(240)
        self._settings_nav_host.hide()
        nav_host_layout = QVBoxLayout(self._settings_nav_host)
        nav_host_layout.setContentsMargins(0, 0, 0, 0)
        nav_host_layout.setSpacing(0)
        body.addWidget(self._settings_nav_host)

        self._main_column = QWidget()
        self._main_column.setObjectName("ChatMainColumn")
        main = QVBoxLayout(self._main_column)
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)
        self.title_bar = ChatTopBar()
        main.addWidget(self.title_bar)
        self._page_stack = QStackedWidget()
        self._chat_page = self._build_chat_page()
        self.settings_panel = SettingsPanel()
        nav_host_layout.addWidget(self.settings_panel.nav_panel)
        self._page_stack.addWidget(self._chat_page)
        self._page_stack.addWidget(self.settings_panel)
        main.addWidget(self._page_stack, 1)
        self._compact_spacer = QWidget()
        self._compact_spacer.hide()
        main.addWidget(self._compact_spacer, 1)
        self._compact_bar = ChatInputBar(compact=True)
        self._compact_bar.hide()
        main.addWidget(self._compact_bar)
        body.addWidget(self._main_column, 1)
        root.addWidget(self._body, 1)

        self._settings_backdrop = SettingsNavBackdrop(self)
        self._settings_backdrop.hide()

        self._chrome = ChromeOverlay(self)
        self._chrome.set_sources(self._sidebar_viewport, self.title_bar, self.input_bar,
                                 self._compact_bar)
        self._chrome.setGeometry(0, 0, self.width(), self.height())
        self._chrome.raise_()

        self._settings_active = False
        self._overlay_open = False
        self._pinned = True
        self._pending_persona = False
        self._pending_source = ""
        self._first_chunk = True
        self._build_sidebar_overlay()
        self._refresh_conversations_ui()
        self._apply_sidebar_mode()
        self._install_shortcuts()
        self._install_tab_order()

    def _build_chat_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("ChatPage")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.message_list = ChatMessageList()
        self.message_list.set_brand_logo(
            title_logo_pixmap(), naiwa_avatar_pixmap(28),
            user_avatar_pixmap(28))
        layout.addWidget(self.message_list, 1)
        self.input_bar = ChatInputBar()
        layout.addWidget(self.input_bar)
        self.attachment_manager = AttachmentManager(self)
        self.input_bar.set_attachment_manager(self.attachment_manager)
        self.input_bar.files_requested.connect(self._choose_attachment_files)
        self.input_bar.files_dropped.connect(
            self.attachment_manager.add_paths)
        self.input_bar.files_pasted.connect(
            self.attachment_manager.add_paths)
        self.input_bar.files_clear_requested.connect(
            self.clear_attachment_content)
        self.input_bar.set_cost_estimator(self._estimate_attachment_cost)
        self.attachment_manager.notice.connect(self.show_notice)
        self.attachment_manager.consent_required.connect(
            self._attachment_consent)
        self.drop_overlay = DropOverlay(self)
        self.setAcceptDrops(True)
        self.message_list.suggestion_clicked.connect(self.input_bar.set_text)
        self.message_list.suggestion_clicked.connect(
            lambda _text: self.input_bar.input.setFocus()
        )

        # Compatibility aliases used by the existing controller and tests.
        self.answer_view = self.message_list
        self._question_input = self.input_bar.input
        self._send_button = self.input_bar.send_button
        self._screenshot_button = self.input_bar.screenshot_button
        self._screenshot_preview = self.input_bar.screenshot_preview
        self._new_conversation_button = self.sidebar.new_button
        self._status_label = self.title_bar.status_label
        self._notice_label = QLabel()
        self._notice_label.hide()
        self._hotkey_hint_label = QLabel()
        self._hotkey_hint_label.setWordWrap(True)
        self._hotkey_hint_label.hide()
        return page

    def _build_sidebar_overlay(self) -> None:
        self._scrim = RoundedScrim(self)
        self._scrim.hide()
        self._scrim.installEventFilter(self)
        self._overlay_panel = SidebarBackdrop(self)
        self._overlay_panel.setObjectName("SidebarOverlay")
        self._overlay_panel.hide()
        self._overlay = self._overlay_panel
        self._overlay_sidebar = SidebarContent(self.session_store,
                                               parent=self._overlay_panel)
        self._overlay_sidebar.new_requested.connect(self.start_new_conversation)
        self._overlay_sidebar.clear_requested.connect(self.clear_conversations)
        self._overlay_sidebar.conversation_selected.connect(self.select_conversation)
        self._overlay_sidebar.delete_requested.connect(self.delete_conversation)
        self._overlay_sidebar.settings_requested.connect(self._open_settings)
        self._overlay_sidebar.persona_requested.connect(self.open_persona_page)
        self._overlay_sidebar.status_clicked.connect(self._status_card_clicked)

    def _install_shortcuts(self) -> None:
        self._new_shortcut = QShortcut(QKeySequence("Ctrl+K"), self)
        self._new_shortcut.activated.connect(self.start_new_conversation)
        self._sidebar_shortcut = QShortcut(QKeySequence("Ctrl+B"), self)
        self._sidebar_shortcut.activated.connect(self.toggle_sidebar)

    def _install_tab_order(self) -> None:
        self.message_list.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        order = [
            self.sidebar.new_button,
            self.sidebar.list,
            self.sidebar.clear_button,
            self.sidebar.persona_row,
            self.sidebar.settings_row,
            self.title_bar.menu_button,
            self.title_bar.settings_button,
            self.title_bar.tray_button,
            self.title_bar.minimize_button,
            self.title_bar.compact_button,
            self.title_bar.pin_button,
            self.message_list,
            self.input_bar.input,
            self.input_bar.screenshot_button,
            self.input_bar.mic_button,
            self.input_bar.send_button,
        ]
        for first, second in zip(order, order[1:]):
            QWidget.setTabOrder(first, second)

    def _apply_sidebar_mode(self) -> None:
        narrow = self.width() < SIDEBAR_BREAKPOINT
        in_chat = not self._compact_mode and not self._settings_active
        animate = in_chat and self.isVisible() and QApplication.platformName() != "offscreen"
        self._update_sidebar_width(260 if in_chat and not narrow else 0, animate=animate)
        self.title_bar.set_menu_visible(in_chat and narrow)
        if not in_chat or not narrow:
            self._close_sidebar_overlay()
        self._chrome.set_compact(self._compact_mode)
        self._chrome.update()

    def _update_sidebar_width(self, target: int, *, animate: bool) -> None:
        key = f"sidebar-width-{id(self)}"
        service = MotionService.instance()
        if target == self._sidebar_target_width:
            if not animate:
                service.stop(key)
                self._set_sidebar_width(target)
            return
        self._sidebar_target_width = target
        viewport = self._sidebar_viewport
        current = viewport.width() if viewport.isVisible() else 0
        if not animate:
            service.stop(key)
            self._set_sidebar_width(target)
            return
        service.animate_value(
            key, current, target, self._set_sidebar_width,
            duration_key="base", easing="standard",
        )

    def _set_sidebar_width(self, width: float) -> None:
        pixels = round(width)
        self._sidebar_viewport.setFixedWidth(pixels)
        self._sidebar_viewport.setVisible(pixels > 0)
        self.sidebar.setVisible(pixels > 0)
        self._sidebar_backdrop.setGeometry(0, 0, pixels + 12, self.height())
        self._sidebar_backdrop.setVisible(pixels > 0)
        if pixels > 0:
            self._sidebar_backdrop.raise_()
            self._body.raise_()
            self._chrome.raise_()
        self._chrome.update()

    def toggle_sidebar(self) -> None:
        if self._compact_mode or self._settings_active:
            return
        if self.width() >= SIDEBAR_BREAKPOINT:
            return
        if self._overlay_open:
            self._close_sidebar_overlay(animated=True)
        else:
            self._open_sidebar_overlay()

    def _open_sidebar_overlay(self) -> None:
        self._overlay_open = True
        self._position_sidebar_overlay()
        if not self._overlay.isVisible():
            self._overlay.move(-self._overlay.width(), 0)
        self._scrim.show()
        self._scrim.raise_()
        self._overlay.show()
        self._overlay.raise_()
        self._overlay_sidebar.refresh()
        self._overlay_sidebar.set_active(self.conversation.id)
        MotionService.instance().animate_value(
            f"sidebar-overlay-{id(self)}", self._overlay.x(), 0,
            self._move_sidebar_overlay, duration_key="base", easing="enter",
        )

    def _close_sidebar_overlay(self, animated: bool = False) -> None:
        self._overlay_open = False
        service = MotionService.instance()
        key = f"sidebar-overlay-{id(self)}"
        if animated and self._overlay.isVisible():
            service.animate_value(
                key, self._overlay.x(), -self._overlay.width(), self._move_sidebar_overlay,
                duration_key="base", easing="exit", done=self._hide_sidebar_overlay,
            )
        else:
            service.stop(key)
            self._hide_sidebar_overlay()

    def _move_sidebar_overlay(self, x: float) -> None:
        self._overlay.move(round(x), 0)

    def _hide_sidebar_overlay(self) -> None:
        self._scrim.hide()
        self._overlay.hide()

    def _position_sidebar_overlay(self) -> None:
        self._scrim.setGeometry(0, 0, self.width(), self.height())
        self._overlay.resize(272, self.height())
        self._overlay_sidebar.setGeometry(12, 12, 260, max(0, self.height() - 24))

    def eventFilter(self, source, event) -> bool:
        if source is self._scrim and event.type() == QEvent.Type.MouseButtonPress:
            self._close_sidebar_overlay(animated=True)
            return True
        return super().eventFilter(source, event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._sidebar_backdrop.resize(self._sidebar_backdrop.width(), self.height())
        if self._settings_active:
            self._update_settings_backdrop()
        self._chrome.setGeometry(0, 0, self.width(), self.height())
        self._apply_sidebar_mode()
        if self._overlay_open:
            self._position_sidebar_overlay()

    def _derive_expanded_minimum_size(self) -> QSize:
        self.layout().activate()
        title_size = self.title_bar.minimumSizeHint()
        chat_size = self._chat_page.minimumSizeHint()
        chat_preferred = self._chat_page.sizeHint()
        compact_size = self._compact_bar.minimumSizeHint()
        return QSize(
            max(title_size.width(), chat_size.width(), compact_size.width()),
            THEME.title_height
            + max(chat_size.height(), chat_preferred.height()),
        )

    def _refresh_expanded_minimum_size(self) -> None:
        self._expanded_minimum_size = self._derive_expanded_minimum_size()
        if self._compact_mode:
            return
        self.setMinimumSize(self._expanded_minimum_size)
        self.resize(
            max(self._expanded_minimum_size.width(), self.width()),
            max(self._expanded_minimum_size.height(), self.height()),
        )

    def _connect_signals(self) -> None:
        self.title_bar.close_requested.connect(self.hide_overlay)
        self.title_bar.minimize_requested.connect(self.minimize_overlay)
        self.title_bar.compact_toggle_requested.connect(
            self.toggle_compact_mode
        )
        self.title_bar.settings_requested.connect(self._open_settings)
        self.title_bar.input_requested.connect(self.enter_input_mode)
        self.title_bar.official_risk_requested.connect(
            self.official_risk_requested.emit
        )
        self.input_bar.send_requested.connect(self._handle_send_or_stop)
        self.input_bar.stop_requested.connect(self._request_stop)
        self.input_bar.voice_requested.connect(self.voice_input_requested.emit)
        self._compact_bar.send_requested.connect(self._handle_compact_send)
        self._compact_bar.stop_requested.connect(self._request_stop)
        self._screenshot_preview.remove_requested.connect(
            self._remove_pending_screenshot
        )
        self.title_bar.pin_toggled.connect(self._pin_changed)
        self.title_bar.menu_requested.connect(self.toggle_sidebar)
        self.sidebar.new_requested.connect(self.start_new_conversation)
        self.sidebar.clear_requested.connect(self.clear_conversations)
        self.sidebar.conversation_selected.connect(self.select_conversation)
        self.sidebar.delete_requested.connect(self.delete_conversation)
        self.sidebar.settings_requested.connect(self._open_settings)
        self.sidebar.persona_requested.connect(self.open_persona_page)
        self.sidebar.status_clicked.connect(self._status_card_clicked)
        self.settings_panel.back_requested.connect(
            self.settings_back_requested.emit
        )
        self.settings_panel.theme_preview.connect(self.apply_theme_setting)
        self.settings_panel.motion_preview.connect(self.apply_motion_setting)
        self.settings_panel.emphasis_preview.connect(self.apply_emphasis_setting)
        self.settings_panel.page_changed.connect(self._settings_page_changed)
        self.settings_panel.save_requested.connect(
            self.settings_save_requested.emit
        )
        self.settings_panel.opacity_preview.connect(self.set_window_opacity)
        self.settings_panel.hotkey_recording_started.connect(
            self.hotkey_recording_started.emit
        )
        self.settings_panel.hotkey_recording_finished.connect(
            self.hotkey_recording_finished.emit
        )
        self.settings_panel.assistant_ball_size_preview.connect(
            self.assistant_ball_size_preview.emit
        )
        self.settings_panel.screen_consent_revoked.connect(
            self.screen_consent_revoked.emit
        )
        self.settings_panel.voice_consent_revoked.connect(
            self.voice_consent_revoked.emit
        )
        self.settings_panel.voice_model_download_requested.connect(
            self.voice_model_download_requested.emit
        )
        self.settings_panel.voice_model_import_requested.connect(
            self.voice_model_import_requested.emit
        )
        self.settings_panel.personalization_preview.connect(
            self.personalization_preview.emit
        )
        self.settings_panel.background_select_requested.connect(
            self.background_select_requested.emit
        )
        self.settings_panel.icon_select_requested.connect(
            self.icon_select_requested.emit
        )
        self.settings_panel.backgrounds_icons_same_requested.connect(
            self.backgrounds_icons_same_requested.emit
        )
        self.settings_panel.reset_personalization_requested.connect(
            self.reset_personalization_requested.emit
        )
        self.settings_panel.create_shortcut_requested.connect(
            self.create_shortcut_requested.emit
        )
        self.settings_panel.delete_shortcut_requested.connect(
            self.delete_shortcut_requested.emit
        )
        self.settings_panel.access_method_requested.connect(
            self.access_method_requested.emit
        )
        self.settings_panel.official_login_requested.connect(
            self.official_login_requested.emit
        )
        self.settings_panel.official_component_import_zip_requested.connect(
            self.official_component_import_zip_requested.emit
        )
        self.settings_panel.official_component_import_folder_requested.connect(
            self.official_component_import_folder_requested.emit
        )
        self.settings_panel.official_risk_read_requested.connect(
            self.official_risk_requested.emit
        )
        self.settings_panel.official_consent_revoked.connect(
            self.official_consent_revoked.emit
        )
        self.settings_panel.browser_mode_requested.connect(
            self.browser_mode_requested.emit
        )
        self.settings_panel.browser_risk_read_requested.connect(
            self.browser_risk_requested.emit
        )
        self.settings_panel.browser_consent_revoked.connect(
            self.browser_consent_revoked.emit
        )
        self.settings_panel.browser_screen_consent_revoked.connect(
            self.browser_screen_consent_revoked.emit
        )
        self.settings_panel.browser_voice_consent_revoked.connect(
            self.browser_voice_consent_revoked.emit
        )
    @Slot()
    def show_overlay(self) -> None:
        """显示窗口、激活并聚焦问题输入框。"""
        if self.isMinimized():
            self.setWindowState(
                self.windowState() & ~Qt.WindowState.WindowMinimized
            )
        show_without_activating = (
            self._no_focus_mode and not self._temporary_input_focus
        )
        self.setAttribute(
            Qt.WidgetAttribute.WA_ShowWithoutActivating,
            show_without_activating,
        )
        self.setWindowOpacity(0.0)
        self.show()
        if (
            os.environ.get("QT_QPA_PLATFORM") != "offscreen"
            and MotionService.instance().multiplier > 0.0
            and not self.isMaximized()
            and not self.isFullScreen()
        ):
            animate_window_scale(self)
        MotionService.instance().animate(
            "window-opacity", 1.0,
            self.setWindowOpacity,
            duration_key="base", easing="enter",
            start=0.0,
        )
        self._apply_sidebar_mode()
        if show_without_activating:
            QTimer.singleShot(0, self._apply_no_activate)
        else:
            self.raise_()
            self.activateWindow()
            if self._compact_mode:
                self._compact_bar.focus_input()
            elif self._page_stack.currentWidget() is self._chat_page:
                self._question_input.setFocus(Qt.FocusReason.ShortcutFocusReason)
            else:
                self.settings_panel.focus_api_key(
                    Qt.FocusReason.ShortcutFocusReason
                )
        QTimer.singleShot(0, self._apply_topmost)

    @Slot()
    def minimize_overlay(self) -> None:
        self._temporary_input_focus = False
        self.title_bar.set_input_mode_active(False)
        self.showMinimized()

    @Slot()
    def _open_settings(self) -> None:
        if self._compact_mode:
            self.set_compact_mode(False)
        self.settings_requested.emit()

    @Slot()
    def toggle_compact_mode(self) -> None:
        service = MotionService.instance()
        active = self._compact_transition
        enabled = not (active[0] if active is not None else self._compact_mode)
        if not self.isVisible() or self.isMaximized() or service.multiplier == 0:
            self.set_compact_mode(enabled)
            return
        start = self.geometry()
        self._clear_compact_transition()
        # Keep the compact layout active during the resize. On Windows the chat
        # layout otherwise clamps intermediate heights to its expanded minimum.
        if not self._compact_mode:
            self.set_compact_mode(True)
        if enabled:
            target = QRect(self.pos(), QSize(self.width(), THEME.compact_height))
        else:
            target = self._restored_expanded_geometry()
        self._compact_transition = (enabled, target)
        self.setMaximumHeight(max(start.height(), target.height()))

        def interpolate(value: float) -> None:
            self.setGeometry(QRect(*(
                round(source + (destination - source) * value)
                for source, destination in zip(start.getRect(), target.getRect())
            )))

        service.animate(
            f"compact-mode-{id(self)}", 1.0, interpolate,
            duration_key="base", easing="standard", start=0.0,
            done=self._finish_compact_transition,
        )

    def _finish_compact_transition(self) -> None:
        active = self._compact_transition
        if active is None:
            return
        enabled, target = active
        self.set_compact_mode(enabled)
        self.setGeometry(target)

    def _clear_compact_transition(self) -> None:
        if self._compact_transition is None:
            return
        MotionService.instance().stop(f"compact-mode-{id(self)}")
        self._compact_transition = None

    def _restored_expanded_geometry(self) -> QRect:
        size = self._expanded_minimum_size.expandedTo(self._expanded_size)
        return restore_window_rect(
            WindowGeometry(self.x(), self.y(), size.width(), size.height()),
            [screen.availableGeometry() for screen in QGuiApplication.screens()],
            QSize(420, 560),
        )

    def set_compact_mode(self, enabled: bool) -> None:
        self._clear_compact_transition()
        if enabled == self._compact_mode:
            if enabled:
                self.setMaximumHeight(THEME.compact_height)
            return

        if enabled:
            self._expanded_size = self.size()
            self._compact_bar.set_text(self._question_input.toPlainText())
            self._compact_bar.show()
            self._compact_spacer.show()
            self._page_stack.hide()
            self.sidebar.hide()
            self._compact_mode = True
            self.setMaximumSize(16777215, THEME.compact_height)
            compact_width = max(
                self.title_bar.minimumSizeHint().width(),
                self._compact_bar.minimumSizeHint().width(),
            )
            self.setMinimumSize(compact_width, THEME.compact_height)
            self.resize(max(compact_width, self.width()), THEME.compact_height)
            self.title_bar.set_compact_mode(True)
        else:
            compact_text = self._compact_bar.text()
            self._compact_mode = False
            self._compact_bar.hide()
            self._compact_spacer.hide()
            self._page_stack.show()
            self.setMaximumSize(16777215, 16777215)
            self.setMinimumSize(self._expanded_minimum_size)
            self.setGeometry(self._restored_expanded_geometry())
            if compact_text:
                self._question_input.setPlainText(compact_text)
            self.title_bar.set_compact_mode(False)

        self._apply_acrylic_material()
        self._apply_sidebar_mode()
        self.compact_mode_changed.emit(self._compact_mode)
        self.update()

    @Slot()
    def hide_overlay(self) -> None:
        self._temporary_input_focus = False
        self.title_bar.set_input_mode_active(False)
        if self._no_focus_mode:
            self.setAttribute(
                Qt.WidgetAttribute.WA_ShowWithoutActivating,
                True,
            )
        def hide_now() -> None:
            self.setWindowOpacity(1.0)
            self.hide()

        MotionService.instance().animate(
            "window-opacity", 0.0,
            self.setWindowOpacity,
            duration_key="slow", easing="exit",
            start=self.windowOpacity(),
            done=hide_now,
        )
        if self._no_focus_mode:
            QTimer.singleShot(0, self._apply_no_activate)

    @Slot()
    def enter_input_mode(self) -> None:
        """No-focus 模式下由用户明确进入临时输入状态。"""
        if not self._no_focus_mode:
            return
        self._temporary_input_focus = True
        self.title_bar.set_input_mode_active(True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, False)
        try:
            set_no_activate(int(self.winId()), False)
        except WindowStyleError:
            pass
        self.show()
        self.raise_()
        self.activateWindow()
        if self._compact_mode:
            self._compact_bar.focus_input()
        elif self._page_stack.currentWidget() is self.settings_panel:
            self.settings_panel.focus_api_key(
                Qt.FocusReason.ActiveWindowFocusReason
            )
        else:
            self._question_input.setFocus(
                Qt.FocusReason.ActiveWindowFocusReason
            )

    @Slot(bool)
    def set_no_focus_mode(self, enabled: bool) -> None:
        self._no_focus_mode = enabled
        self._temporary_input_focus = False
        self.setAttribute(
            Qt.WidgetAttribute.WA_ShowWithoutActivating,
            enabled,
        )
        self.title_bar.set_no_focus_mode(enabled)
        self.title_bar.set_input_mode_active(False)
        self._refresh_expanded_minimum_size()
        self._apply_sidebar_mode()
        self._apply_no_activate()

    @Slot(float)
    def set_window_opacity(self, opacity: float) -> None:
        self._glass_opacity = clamp_glass_opacity(opacity)
        self._apply_readability_opacity(self._glass_opacity)
        self._invalidate_glass_cache()

    def apply_brand(self, runtime: BrandRuntime) -> None:
        self._brand_runtime = runtime
        self.setWindowTitle(runtime.software_name)
        self.setWindowIcon(load_app_icon(str(runtime.app_icon_path)))
        self.title_bar.apply_brand(runtime)
        pixmap = title_logo_pixmap()
        avatar = naiwa_avatar_pixmap(28)
        user = user_avatar_pixmap(28)
        self.sidebar.set_brand(runtime.interface_name, pixmap)
        self._overlay_sidebar.set_brand(runtime.interface_name, pixmap)
        self.sidebar.set_status_avatar(avatar)
        self._overlay_sidebar.set_status_avatar(avatar)
        self.message_list.set_brand_logo(pixmap, avatar, user)
        self._background_renderer.configure(runtime)
        self.update()

    def _apply_readability_opacity(self, opacity: float) -> None:
        # The flat design keeps text opaque; below 60% the top-bar labels get a
        # small scrim so they stay readable over the desktop.
        alpha = readability_scrim_alpha(opacity)
        if alpha:
            background = f"rgba(255,255,255,{alpha})" if self._theme_mode == "light" else f"rgba(0,0,0,{alpha})"
            style = f"background-color: {background}; border-radius: 8px; padding: 1px 6px;"
        else:
            style = "background-color: transparent;"
        self.title_bar.title_label.setStyleSheet(
            "font-size:15px; font-weight:600;" + style
        )
        self.title_bar.status_label.setStyleSheet("font-size:12px;" + style)
        self.settings_panel.set_readability_opacity(opacity)
        self.update()

    def set_acrylic_enabled(self, enabled: bool) -> None:
        self._acrylic_requested = enabled
        if IS_WINDOWS:
            availability = acrylic_availability(
                windows_build=current_windows_build(),
            )
            supported = availability.supported
            reason = availability.reason
        else:
            supported = False
            reason = "当前操作系统不支持 Windows Acrylic，已使用 Qt 自绘玻璃。"
        self._acrylic_reason = reason
        self.settings_panel.set_acrylic_availability(supported, reason)
        self._apply_acrylic_material()
        self._invalidate_glass_cache()

    @property
    def glass_opacity(self) -> float:
        return self._glass_opacity

    @property
    def acrylic_active(self) -> bool:
        return self._acrylic_active

    @property
    def acrylic_requested(self) -> bool:
        return self._acrylic_requested

    @property
    def acrylic_reason(self) -> str:
        return self._acrylic_reason

    @property
    def is_compact(self) -> bool:
        return self._compact_mode

    @Slot()
    def _apply_acrylic_material(self) -> None:
        if not self.isVisible() or not IS_WINDOWS:
            self._acrylic_active = False
            return
        self._acrylic_active = apply_acrylic_material(
            int(self.winId()),
            self._acrylic_requested,
        )
        self._invalidate_glass_cache()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        colors = TOKENS[self._theme_mode]
        path = window_path(QRectF(self.rect()))
        background = QColor(colors["bg"])
        background.setAlphaF(self._glass_opacity)
        painter.fillPath(path, background)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(colors["border"]), 1))
        painter.drawPath(path)
        painter.end()

    def _native_resize_hit_test(self, global_position: QPoint) -> int:
        if self._resize_user32 is None:
            return 0
        native_rect = wintypes.RECT()
        if not self._resize_user32.GetWindowRect(
            wintypes.HWND(int(self.winId())),
            ctypes.byref(native_rect),
        ):
            return 0
        native_width = max(1, native_rect.right - native_rect.left)
        native_height = max(1, native_rect.bottom - native_rect.top)
        scale_x = self.width() / native_width
        scale_y = self.height() / native_height
        position = QPoint(
            min(
                self.width() - 1,
                max(0, round((global_position.x() - native_rect.left) * scale_x)),
            ),
            min(
                self.height() - 1,
                max(0, round((global_position.y() - native_rect.top) * scale_y)),
            ),
        )
        return self._resize_hit_test_local(position)

    def _resize_hit_test_local(self, position: QPoint) -> int:
        x = position.x()
        y = position.y()
        width = self.width()
        height = self.height()
        if not (0 <= x < width and 0 <= y < height):
            return 0

        border = THEME.resize_border
        if self._compact_mode:
            if x < border:
                return HTLEFT
            if x >= width - border:
                return HTRIGHT
            return 0

        corner = THEME.resize_corner
        left = x < border
        right = x >= width - border
        top = y < border
        bottom = y >= height - border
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

    def _invalidate_glass_cache(self) -> None:
        self._glass_cache = None
        self._glass_cache_key = None
        self.update()

    def restore_saved_geometry(self, geometry: WindowGeometry | None) -> None:
        screens = [
            screen.availableGeometry()
            for screen in QGuiApplication.screens()
        ]
        restored = restore_window_rect(
            geometry,
            screens,
            QSize(420, 560),
        )
        self.setGeometry(restored)
        self._expanded_size = restored.size()

    def current_window_geometry(self) -> WindowGeometry:
        rect = self.geometry()
        width = max(
            self._expanded_minimum_size.width(),
            self._expanded_size.width(),
        )
        height = max(
            self._expanded_minimum_size.height(),
            self._expanded_size.height(),
        )
        return WindowGeometry(
            x=rect.x(),
            y=rect.y(),
            width=width if self._compact_mode else rect.width(),
            height=height if self._compact_mode else rect.height(),
        )

    @Slot()
    def _fade_switch(self, switch) -> None:
        overlay = getattr(self, "_page_overlay", None)
        if overlay is not None:
            overlay.deleteLater()
            self._page_overlay = None
        if not self.isVisible() or MotionService.instance().multiplier == 0.0:
            switch()
            return
        snapshot = self.grab()
        switch()
        overlay = SnapshotOverlay(snapshot, self)
        overlay.setGeometry(self.rect())
        overlay.show()
        overlay.raise_()
        self._page_overlay = overlay

        def finish() -> None:
            overlay.hide()
            overlay.deleteLater()
            if getattr(self, "_page_overlay", None) is overlay:
                self._page_overlay = None

        MotionService.instance().animate(
            "page-fade", 0.0,
            lambda value: overlay.set_opacity(1.0 - value),
            duration_key="base", easing="enter", start=1.0,
            done=finish,
        )

    def show_settings_page(self) -> None:
        self._fade_switch(self._show_settings_page)

    def _show_settings_page(self) -> None:
        if self._compact_mode:
            self.set_compact_mode(False)
        self._settings_active = True
        self._root_layout.setContentsMargins(0, 0, 0, 0)
        self._settings_nav_host.show()
        self.title_bar.set_settings_page_active(True)
        self.title_bar.set_left_inset(0)
        self._apply_sidebar_mode()
        self.input_bar.hide()
        self._page_stack.setCurrentWidget(self.settings_panel)
        self._settings_page_changed(self.settings_panel.tabs.currentIndex())
        self._update_settings_backdrop()
        if self._pending_persona:
            self._pending_persona = False
            self.settings_panel.show_persona_page()
        else:
            self.settings_panel.focus_api_key(
                Qt.FocusReason.ShortcutFocusReason
            )

    def _update_settings_backdrop(self) -> None:
        if not self._settings_active:
            self._settings_backdrop.hide()
            return
        narrow = self.width() < 860
        if narrow:
            self._settings_nav_host.hide()
            self.title_bar.set_left_inset(0)
            self._settings_backdrop.hide()
            self._chrome.set_settings(False)
            return
        self._settings_nav_host.show()
        self.title_bar.set_left_inset(0)
        self._settings_backdrop.setGeometry(0, 0, 240,
                                            max(0, self.height()))
        self._settings_backdrop.show()
        self._settings_backdrop.raise_()
        self._body.raise_()
        self._chrome.raise_()
        self._chrome.set_settings(True)

    def _settings_page_changed(self, index: int) -> None:
        if self._settings_active:
            self.title_bar.set_settings_context(
                self.settings_panel.tabs.tabText(index)
            )

    @Slot()
    def show_chat_page(self) -> None:
        self._fade_switch(self._show_chat_page)

    def _show_chat_page(self) -> None:
        if self._api_config is not None:
            self.set_window_opacity(self._api_config.opacity)
        self._settings_active = False
        self._settings_nav_host.hide()
        self._root_layout.setContentsMargins(12, 12, 12, 12)
        self.title_bar.set_settings_page_active(False)
        self.title_bar.set_settings_context(None)
        self.title_bar.set_left_inset(0)
        self._settings_backdrop.hide()
        self._chrome.set_settings(False)
        self.input_bar.show()
        self._page_stack.setCurrentWidget(self._chat_page)
        self._apply_sidebar_mode()
        if self._compact_mode:
            self._compact_bar.focus_input()
        else:
            self._question_input.setFocus(Qt.FocusReason.ShortcutFocusReason)

    def current_settings_values(self) -> SettingsValues:
        return self.settings_panel.values()

    @property
    def is_busy(self) -> bool:
        return self._thread is not None and self._thread.isRunning()

    @property
    def auto_send_screenshot(self) -> bool:
        return bool(
            self._api_config and self._api_config.auto_send_screenshot
        )

    def set_pending_screenshot(self, image) -> None:
        if self._compact_mode:
            self.set_compact_mode(False)
        self._screenshot_preview.set_image(image)
        self.show_chat_page()
        self._question_input.setFocus()

    def pending_screenshot(self):
        return self._screenshot_preview.image()

    @Slot()
    def send_pending_screenshot(self) -> None:
        self._start_request()

    def send_screen_recognition(
        self,
        image,
        prompt: str,
    ) -> bool:
        if self.is_busy:
            return False
        self.set_pending_screenshot(image)
        self._question_input.setPlainText(prompt)
        self.show_overlay()
        self._start_request(screen_recognition=True)
        return self.is_busy

    @Slot()
    def _remove_pending_screenshot(self) -> None:
        if self.is_busy:
            return
        self._screenshot_preview.clear_image()
        self._status_label.setText("已删除截图")

    def load_api_settings(self, config: AppConfig, api_key: str | None) -> None:
        self._api_config = config
        self._api_key = api_key
        self.settings_panel.set_values(config, api_key)
        self.apply_emphasis_setting(getattr(config, "control_emphasis", "更轻"))
        self.apply_attachment_consent(
            getattr(config, "attachment_consent_version", 0))
        self.apply_theme_setting(getattr(config, "theme", "system"))
        self.apply_motion_setting(getattr(config, "motion_mode", "system"))
        self.set_model(config.model)
        self.sidebar.set_api(api_key is not None)
        self._overlay_sidebar.set_api(api_key is not None)
        self.set_voice_available(bool(config.voice_enabled))
        self.set_no_focus_mode(config.no_focus_mode)
        self.set_window_opacity(config.opacity)
        self.set_acrylic_enabled(config.acrylic_enabled)
        self.set_hotkey_hint(config.hotkey, config.screenshot_hotkey)
        self.set_compact_mode(config.compact_mode)

    def update_api_settings(self, config: AppConfig, api_key: str) -> None:
        self._api_config = config
        self._api_key = api_key
        self.apply_emphasis_setting(getattr(config, "control_emphasis", "更轻"))
        self.apply_attachment_consent(
            getattr(config, "attachment_consent_version", 0))
        self.apply_theme_setting(getattr(config, "theme", "system"))
        self.apply_motion_setting(getattr(config, "motion_mode", "system"))
        self.set_model(config.model)
        self.sidebar.set_api(api_key is not None)
        self._overlay_sidebar.set_api(api_key is not None)
        self.set_voice_available(bool(config.voice_enabled))
        self.set_no_focus_mode(config.no_focus_mode)
        self.set_window_opacity(config.opacity)
        self.set_acrylic_enabled(config.acrylic_enabled)
        self.set_hotkey_hint(config.hotkey, config.screenshot_hotkey)
        self.hide_notice()
        self.show_status("设置已更新")

    def set_hotkey_hint(self, chat: str, screenshot: str) -> None:
        self._hotkey_hint_label.setText(f"问答 {chat} · 截图 {screenshot}")
        self.input_bar.screenshot_button.setToolTip(f"区域截图（{screenshot}）")

    @Slot(str)
    def show_status(self, message: str) -> None:
        self._status_label.setText(message)

    @Slot(str)
    def show_notice(self, message: str) -> None:
        self._notice_label.setText(message)
        if hasattr(self, "message_list"):
            self.message_list.add_error(message)

    @Slot()
    def hide_notice(self) -> None:
        self._notice_label.clear()

    def set_settings_status(self, message: str, is_error: bool = False) -> None:
        self.settings_panel.set_status(message, is_error)

    def apply_theme_setting(self, mode: str) -> None:
        self._theme_setting = mode if mode in ("light", "dark", "system") else "system"
        self.set_theme_mode(self._resolved_theme(self._theme_setting))

    def apply_motion_setting(self, mode: str) -> None:
        MotionService.instance().set_mode(mode)

    def _estimate_attachment_cost(self, tokens: int):
        model = (
            self._api_config.model if self._api_config is not None
            else "deepseek-flash"
        )
        return estimate_input_cost(tokens, model)

    def clear_attachment_content(self) -> None:
        removed = self._chat_session.clear_attachment_content()
        self.attachment_manager.clear()
        self.show_notice(
            "已清除本会话的附件内容；文件名摘要保留。"
            if removed else "本会话没有可清除的附件内容。"
        )

    def _choose_attachment_files(self) -> None:
        from PySide6.QtWidgets import QFileDialog
        paths, _filter = QFileDialog.getOpenFileNames(
            self, "添加文件", "", "所有文件 (*)")
        if paths:
            self.attachment_manager.add_paths(paths)

    def _attachment_consent(self, paths: list[str]) -> None:
        dialog = AttachmentConsentDialog(self)
        if dialog.exec():
            self.attachment_manager.grant_consent(paths)
            self.attachment_consent_granted.emit()
        else:
            self.attachment_manager.decline_consent()

    def apply_attachment_consent(self, version: int) -> None:
        self.attachment_manager.set_consent_version(version)
        if version < CONSENT_VERSION:
            self.attachment_manager.revoke_consent()
        self.settings_panel.set_attachment_consent(version)

    def dragEnterEvent(self, event) -> None:
        if self._compact_mode:
            event.ignore()
            return
        if ChatInputBar._local_files(event.mimeData()):
            event.acceptProposedAction()
            self.drop_overlay.show_hint()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:
        if not self._compact_mode and ChatInputBar._local_files(
                event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event) -> None:
        self.drop_overlay.hide_hint()
        super().dragLeaveEvent(event)

    def dropEvent(self, event) -> None:
        files = ChatInputBar._local_files(event.mimeData())
        self.drop_overlay.hide_hint()
        if files and not self._compact_mode:
            event.acceptProposedAction()
            self.attachment_manager.add_paths(files)
        else:
            event.ignore()

    def apply_emphasis_setting(self, name: str) -> None:
        emphasis.apply(name)
        self.setStyleSheet(build_qss(self._theme_mode))
        self.update()
        for child in self.findChildren(QWidget):
            child.update()

    def _system_theme_changed(self, _scheme) -> None:
        if self._theme_setting == "system":
            self.set_theme_mode(self._resolved_theme("system"))

    def _resolved_theme(self, mode: str) -> str:
        if mode in ("light", "dark"):
            return mode
        hints = QGuiApplication.styleHints()
        return "dark" if hints.colorScheme() == Qt.ColorScheme.Dark else "light"

    def set_model(self, model: str) -> None:
        if hasattr(self, "title_bar"):
            self.title_bar.set_model(model)
            self.sidebar.set_model(model)
            self._overlay_sidebar.set_model(model)

    def set_theme_mode(self, mode: str) -> None:
        if mode not in ("light", "dark"):
            return
        overlay = None
        if self.isVisible() and MotionService.instance().multiplier > 0:
            snap = self.grab()
            overlay = ThemeFadeOverlay(snap, self)
            overlay.setGeometry(self.rect())
            overlay.show()
            overlay.raise_()
        self._theme_mode = mode
        qss = build_qss(mode)
        self.setStyleSheet(qss)
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(qss)
        self.theme_applied.emit(mode)
        app = QApplication.instance()
        if app is not None:
            app.setPalette(build_palette(mode))
        self.update()
        if overlay is not None:
            MotionService.instance().animate(
                "theme-fade", 0.0,
                lambda value: overlay.set_opacity(1.0 - value),
                duration_key="base", easing="enter", start=1.0,
                done=overlay.deleteLater,
            )

    def set_official_mode_badge(self, visible: bool) -> None:
        self.title_bar.set_official_mode_badge(visible)

    def set_official_login_state(self, state: str) -> None:
        self.title_bar.set_official_login_state(state)

    @Slot()
    def prepare_exit(self) -> None:
        self._allow_close = True
        self.close()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self._topmost_timer.start()
        QTimer.singleShot(0, self._apply_topmost)
        QTimer.singleShot(0, self._apply_acrylic_material)
        if self._no_focus_mode and not self._temporary_input_focus:
            QTimer.singleShot(0, self._apply_no_activate)

    def hideEvent(self, event: QHideEvent) -> None:
        self._finish_compact_transition()
        MotionService.instance().finish(f"sidebar-width-{id(self)}")
        self._close_sidebar_overlay()
        self._topmost_timer.stop()
        super().hideEvent(event)

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() in (
            QEvent.Type.ActivationChange,
            QEvent.Type.WindowStateChange,
        ):
            self.update()
        if (
            event.type() == QEvent.Type.WindowStateChange
            and self.isVisible()
            and not self.isMinimized()
        ):
            QTimer.singleShot(0, self._apply_acrylic_material)
        if event.type() == QEvent.Type.WindowDeactivate and self.isVisible():
            QTimer.singleShot(0, self._apply_topmost)

    def handle_application_state(self, state: Qt.ApplicationState) -> None:
        if state == Qt.ApplicationState.ApplicationInactive and self.isVisible():
            if self._no_focus_mode:
                self._temporary_input_focus = False
                self.title_bar.set_input_mode_active(False)
                self.setAttribute(
                    Qt.WidgetAttribute.WA_ShowWithoutActivating,
                    True,
                )
                QTimer.singleShot(0, self._apply_no_activate)
            QTimer.singleShot(0, self._apply_topmost)

    @Slot()
    def _apply_topmost(self) -> None:
        if not self.isVisible() or not IS_WINDOWS:
            return
        try:
            if getattr(self, "_pinned", True):
                apply_topmost(int(self.winId()))
            else:
                remove_topmost(int(self.winId()))
            if self._no_focus_mode and not self._temporary_input_focus:
                set_no_activate(int(self.winId()), True)
        except TopmostError as exc:
            self._status_label.setToolTip(str(exc))
        except WindowStyleError:
            self._status_label.setToolTip("不抢焦点设置失败")

    @Slot()
    def _apply_no_activate(self) -> None:
        if not IS_WINDOWS:
            return
        try:
            set_no_activate(
                int(self.winId()),
                self._no_focus_mode and not self._temporary_input_focus,
            )
        except WindowStyleError:
            self._status_label.setToolTip("不抢焦点设置失败")

    @Slot()
    def _handle_enter(self) -> None:
        if self._thread is not None and self._thread.isRunning():
            return
        self._start_request()

    @Slot()
    def _handle_compact_send(self) -> None:
        if self._thread is not None and self._thread.isRunning():
            return
        self._pending_source = "quick"
        self.set_compact_mode(False)
        self._start_request()

    @Slot()
    def _handle_send_or_stop(self) -> None:
        if self._thread is not None and self._thread.isRunning():
            self._request_stop()
        else:
            self._start_request()

    @Slot()
    def _start_request(
        self,
        screen_recognition: bool = False,
    ) -> None:
        if self._thread is not None and self._thread.isRunning():
            return
        if self._compact_mode:
            self.set_compact_mode(False)

        question = self._question_input.toPlainText().strip()
        pending_image = self.pending_screenshot()
        drafts = self.attachment_manager.ready_drafts
        if self.attachment_manager.has_parsing:
            self._status_label.setText("附件解析中，请稍候")
            return
        if not question and pending_image is None and not drafts:
            self._status_label.setText("请先输入问题")
            self._question_input.setFocus()
            return

        if (
            self._api_config is not None
            and self._api_config.access_method == "official_browser"
        ):
            if screen_recognition:
                self._screenshot_preview.clear_image()
            self.show_notice(
                "当前是官网浏览器模式：本软件不会向 API 发送问题。"
                "请直接在官网页面输入，或切换回 API 接入。"
            )
            self._status_label.setText("浏览器模式不经过本软件聊天框")
            self.settings_requested.emit()
            return
        if not self._api_config or not self._api_key:
            if screen_recognition:
                self._screenshot_preview.clear_image()
            self.show_notice("尚未配置 API Key，请先打开设置并保存。")
            self.settings_requested.emit()
            return

        try:
            provider = create_chat_provider(self._api_config.access_method)
        except ProviderUnavailableError as exc:
            if screen_recognition:
                self._screenshot_preview.clear_image()
            self.show_notice(str(exc))
            self._status_label.setText("接入方式不可用")
            return

        image_data_url: str | None = None
        if pending_image is not None:
            model_error = provider.image_support_error(
                self._api_config.model
            )
            if model_error:
                if screen_recognition:
                    self._screenshot_preview.clear_image()
                self.show_notice(model_error)
                self._status_label.setText("当前模型不能发送图片")
                return
            try:
                image_data_url = image_to_data_url(
                    pending_image,
                    max_edge=(
                        self._api_config.screen_recognition_image_max_edge
                        if screen_recognition
                        else self._api_config.image_max_edge
                    ),
                )
            except ImagePayloadError as exc:
                if screen_recognition:
                    self._screenshot_preview.clear_image()
                self.show_notice(str(exc))
                self._status_label.setText("截图处理失败")
                return

        if not question:
            question = (
                "请解答这张截图中的题目。" if pending_image is not None
                else "请阅读这些附件。"
            )
        budget = getattr(self._api_config, "attachment_token_budget", 48000)
        api_text, display_text, skipped = compose_prompt(
            question, drafts, token_budget=budget)

        source = self._pending_source
        if not source and screen_recognition:
            source = "recognition"
        self._pending_source = ""
        if source:
            self._ensure_source_conversation(source)

        try:
            if drafts:
                self._chat_session.prune_attachment_history(480_000)
            messages = self._chat_session.begin_turn(
                api_text,
                image_data_url=image_data_url,
                display_text=display_text,
                attachment_names=[draft.name for draft in drafts],
            )
        except (RuntimeError, ValueError) as exc:
            if screen_recognition:
                self._screenshot_preview.clear_image()
            self._status_label.setText(str(exc))
            return

        self._pending_question = display_text
        self.session_store.record_question(
            self.conversation, display_text,
            has_image=image_data_url is not None,
        )
        self.message_list.add_user(display_text, image_data_url)
        if drafts:
            self.attachment_manager.clear()
        self._question_input.clear()
        self._compact_bar.set_text("")
        self.hide_notice()
        if skipped:
            self.show_notice(f"已跳过 {len(skipped)} 个超出预算的附件")
        self.answer_view.begin_response()
        self._set_state("thinking")
        self._stream_kind = ""
        self._stream_message = ""
        self._first_chunk = True
        self._active_screen_recognition = screen_recognition
        self._set_busy(True)
        if screen_recognition:
            self._status_label.setText("正在识别当前屏幕")

        self._thread = QThread(self)
        self._worker = ProviderChatWorker(
            provider,
            ChatRequest(
                config=self._api_config,
                credential=self._api_key,
                messages=apply_persona(
                    messages, self._api_config.persona, self.conversation.source,
                ),
            ),
        )
        self._worker.moveToThread(self._thread)

        self._thread.started.connect(self._worker.run)
        self._worker.chunk_ready.connect(self._on_chunk)
        self._worker.completed.connect(self._remember_completed)
        self._worker.cancelled.connect(self._remember_cancelled)
        self._worker.failed.connect(self._remember_failed)
        self._worker.completed.connect(self._worker.deleteLater)
        self._worker.cancelled.connect(self._worker.deleteLater)
        self._worker.failed.connect(self._worker.deleteLater)
        self._worker.completed.connect(self._thread.quit)
        self._worker.cancelled.connect(self._thread.quit)
        self._worker.failed.connect(self._thread.quit)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.finished.connect(self._on_thread_finished)
        self._thread.start()

    @Slot(str)
    def _ensure_source_conversation(self, source: str) -> None:
        current = self.conversation
        if current.source == source and not current.is_empty:
            return
        if current.is_empty:
            conversation = self.session_store.create(source, activate=True)
            self.session_store.delete(current.id)
        else:
            conversation = self.session_store.create(source, activate=True)
        self.message_list.load(conversation)
        self.title_bar.set_title(conversation.title or "新对话")

    @Slot(str)
    def _on_chunk(self, chunk: str) -> None:
        if self._first_chunk:
            self._first_chunk = False
            self._set_state("answering")
        self.answer_view.append_chunk(chunk)

    @Slot()
    def _request_stop(self) -> None:
        if self._worker is None:
            return
        self._worker.request_stop()
        self._send_button.setEnabled(False)
        self._send_button.setText("正在停止...")
        self._status_label.setText("正在停止生成")

    def stop_request_then(self, callback) -> None:
        """Safely stop generation and run an action after cleanup."""
        if self._thread is None or not self._thread.isRunning():
            QTimer.singleShot(0, callback)
            return
        self._after_stop_callback = callback
        self._request_stop()

    @Slot(str)
    def _remember_completed(self, answer: str) -> None:
        self._stream_kind = "completed"
        self._stream_message = answer

    @Slot(str)
    def _remember_cancelled(self, partial_answer: str) -> None:
        self._stream_kind = "cancelled"
        self._stream_message = partial_answer

    @Slot(str)
    def _remember_failed(self, message: str) -> None:
        self._stream_kind = "failed"
        self._stream_message = message

    @Slot()
    def _on_thread_finished(self) -> None:
        self._thread = None
        self._worker = None
        screen_recognition = self._active_screen_recognition
        self._active_screen_recognition = False
        self._screenshot_preview.clear_image()

        if self._closing_after_stop:
            self._closing_after_stop = False
            self.close()
            return

        if self._stream_kind == "completed":
            source = "recognition" if screen_recognition else self.conversation.source
            record_answer_structure(source, self._stream_message)
            self._chat_session.complete_turn(self._stream_message)
            self.session_store.touch(self.conversation)
            self.answer_view.end_response(True)
            self._status_label.setText(
                "屏幕识别完成"
                if screen_recognition
                else f"回答完成 · 第 {self._chat_session.turn_count} 轮"
            )
            self._set_state("idle", self._status_label.text())
        elif self._stream_kind == "cancelled":
            self._chat_session.cancel_turn()
            self.answer_view.end_response(False)
            self._question_input.setPlainText(self._pending_question)
            self._status_label.setText(
                "已取消屏幕识别"
                if screen_recognition
                else "已停止生成"
            )
            self._set_state("idle", self._status_label.text())
        else:
            self._chat_session.cancel_turn()
            self.answer_view.show_error(self._stream_message)
            self._question_input.setPlainText(self._pending_question)
            self._status_label.setText(
                "屏幕识别失败"
                if screen_recognition
                else "请求失败"
            )
            self._set_state("error", "出错")

        self._set_busy(False)
        callback = self._after_stop_callback
        self._after_stop_callback = None
        if callback is not None:
            QTimer.singleShot(0, callback)
            return
        if self._compact_mode:
            self._compact_bar.focus_input()
        else:
            self._question_input.setFocus()

    @Slot()
    def start_new_conversation(self) -> None:
        if self.is_busy:
            if not self._confirm_stop_current("新建会话"):
                return
            self.stop_request_then(self._new_conversation_now)
            return
        self._new_conversation_now()

    def _new_conversation_now(self) -> None:
        self.session_store.new_conversation(self.conversation.source)
        self._apply_conversation(self.conversation.id)
        self.input_bar.focus_input()

    def _confirm_stop_current(self, action: str) -> bool:
        from PySide6.QtWidgets import QDialog

        from .design.components import Dialog

        dialog = Dialog("停止当前回答？", f"{action}会停止正在生成的回答。")
        cancel = dialog.add_button("取消")
        confirm = dialog.add_button("停止并继续", "primary")
        cancel.clicked.connect(dialog.reject)
        confirm.clicked.connect(dialog.accept)
        return dialog.exec() == QDialog.DialogCode.Accepted

    def _confirm_clear(self) -> bool:
        from PySide6.QtWidgets import QDialog

        from .design.components import Dialog

        dialog = Dialog("清空全部会话？", "所有会话只保存在内存中，清空后无法恢复。")
        cancel = dialog.add_button("取消")
        confirm = dialog.add_button("清空", "danger")
        cancel.clicked.connect(dialog.reject)
        confirm.clicked.connect(dialog.accept)
        return dialog.exec() == QDialog.DialogCode.Accepted

    @Slot(int)
    def select_conversation(self, conversation_id: int) -> None:
        if conversation_id == self.conversation.id:
            self._close_sidebar_overlay()
            return
        if self.is_busy:
            if not self._confirm_stop_current("切换会话"):
                return
            self.stop_request_then(
                lambda: self._apply_conversation(conversation_id)
            )
            return
        self._apply_conversation(conversation_id)

    def _apply_conversation(self, conversation_id: int) -> None:
        manager = getattr(self, "attachment_manager", None)
        if manager is not None:
            manager.clear()
        if not self.session_store.set_active(conversation_id):
            return
        conversation = self.conversation
        self.message_list.load(conversation)
        self.title_bar.set_title(conversation.title or "新对话")
        self.input_bar.clear()
        self.input_bar.clear_screenshot()
        self.hide_notice()
        self._status_label.setText("待机")
        self.sidebar.refresh()
        self._overlay_sidebar.refresh()
        self.sidebar.set_active(conversation.id)
        self._overlay_sidebar.set_active(conversation.id)
        self._close_sidebar_overlay()
        if not self._compact_mode:
            self.input_bar.focus_input()

    @Slot(int)
    def delete_conversation(self, conversation_id: int) -> None:
        manager = getattr(self, "attachment_manager", None)
        if manager is not None:
            manager.clear()
        conversation = self.session_store.get(conversation_id)
        if conversation is None:
            return
        if self.is_busy and conversation_id == self.conversation.id:
            if not self._confirm_stop_current("删除当前会话"):
                return
            self.stop_request_then(lambda: self._delete_conversation_now(conversation_id))
            return
        self._delete_conversation_now(conversation_id)

    def _delete_conversation_now(self, conversation_id: int) -> None:
        was_active = conversation_id == self.conversation.id
        if not self.session_store.delete(conversation_id):
            return
        if was_active:
            self._apply_conversation(self.conversation.id)
        else:
            self.sidebar.refresh()
            self._overlay_sidebar.refresh()

    @Slot()
    def clear_conversations(self) -> None:
        manager = getattr(self, "attachment_manager", None)
        if manager is not None:
            manager.clear()
        if not self._confirm_clear():
            return
        if self.is_busy:
            self.stop_request_then(self._clear_conversations_now)
            return
        self._clear_conversations_now()

    def _clear_conversations_now(self) -> None:
        self.session_store.clear()
        self._apply_conversation(self.conversation.id)

    def _refresh_conversations_ui(self) -> None:
        if not hasattr(self, "sidebar"):
            return
        self.sidebar.refresh()
        self._overlay_sidebar.refresh()
        self.sidebar.set_mode(self._mode_label())
        self._overlay_sidebar.set_mode(self._mode_label())
        conversation = self.conversation
        self.title_bar.set_title(conversation.title or "新对话")
        self.sidebar.set_active(conversation.id)
        self._overlay_sidebar.set_active(conversation.id)

    @Slot(int)
    def refresh_assistant_conversation(self, conversation_id: int) -> None:
        if self.conversation.id == conversation_id and not self.is_busy:
            self.message_list.load(self.conversation)

    def _mode_label(self) -> str:
        return {
            "quiz": "搜题模式",
            "assistant": "助手模式",
            "quick": "快速对话",
            "recognition": "屏幕识别",
        }.get(self.conversation.source, "搜题模式")

    def _pin_changed(self, pinned: bool) -> None:
        self._pinned = pinned
        self._apply_topmost()

    def _status_card_clicked(self) -> None:
        if not self._api_key:
            self._open_settings()
        else:
            self.show_status("API Key 已配置")

    def open_persona_page(self) -> None:
        self._pending_persona = True
        self.settings_requested.emit()

    def set_pet_status(self, text: str) -> None:
        if hasattr(self, "sidebar"):
            self.sidebar.set_pet(text)
            self._overlay_sidebar.set_pet(text)

    def set_voice_available(self, available: bool) -> None:
        self.input_bar.set_voice_available(available)

    def set_listening(self, listening: bool) -> None:
        self.input_bar.set_listening(listening)
        self._set_state("listening" if listening else "idle")

    def _set_state(self, state: str, text: str = "") -> None:
        if hasattr(self, "title_bar"):
            self.title_bar.set_state(state, text)

    def _set_busy(self, busy: bool) -> None:
        self.input_bar.set_busy(busy)
        self._compact_bar.set_busy(busy)
        self._screenshot_button.setEnabled(not busy)
        self._screenshot_preview.remove_button.setEnabled(not busy)
        self._new_conversation_button.setEnabled(not busy)
        if busy:
            self._set_state("thinking")
        elif self._status_label.text() in ("正在生成", "正在停止..."):
            self._set_state("idle")

    def closeEvent(self, event: QCloseEvent) -> None:
        manager = getattr(self, "attachment_manager", None)
        if manager is not None:
            manager.clear()
        if not self._allow_close:
            self.hide()
            event.ignore()
            return

        if self._thread is not None and self._thread.isRunning():
            self._closing_after_stop = True
            if self._worker is not None:
                self._worker.request_stop()
            self._send_button.setEnabled(False)
            self._status_label.setText("正在停止...")
            event.ignore()
            return

        event.accept()
        self._background_renderer.shutdown()
        self._screenshot_preview.clear_image()
        self.shutdown_complete.emit()
