"""Tabbed access, hotkey, and appearance settings panel."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field

from PySide6.QtCore import QSignalBlocker, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QKeyEvent, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QTabBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..config import (
    DEFAULT_ACCESS_METHOD,
    DEFAULT_ASSISTANT_BALL_SIZE,
    DEFAULT_BROWSER_CLIPBOARD_AUTO_CLEAR,
    DEFAULT_BROWSER_CLIPBOARD_CLEAR_SECONDS,
    DEFAULT_SCREEN_RECOGNITION_IMAGE_MAX_EDGE,
    DEFAULT_SCREEN_RECOGNITION_PROMPT,
    DEFAULT_VOICE_AUTO_LISTEN,
    DEFAULT_VOICE_AUTO_SEND,
    DEFAULT_VOICE_ENABLED,
    DEFAULT_VOICE_LANGUAGE,
    DEFAULT_VOICE_MAX_RECORD_SECONDS,
    DEFAULT_VOICE_SILENCE_SECONDS,
    DEFAULT_VOICE_START_TONE_ENABLED,
    DEFAULT_WORK_MODE,
    DEFAULT_BACKGROUND_BLUR,
    DEFAULT_BACKGROUND_DIM,
    DEFAULT_BACKGROUND_MODE,
    MAX_BACKGROUND_DIM,
    MAX_INTERFACE_NAME_LENGTH,
    MAX_SOFTWARE_NAME_LENGTH,
    MIN_BACKGROUND_DIM,
    MAX_ASSISTANT_BALL_SIZE,
    MIN_ASSISTANT_BALL_SIZE,
    AppConfig,
    PersonalizationConfig,
)
from ..hotkey_definitions import HOTKEY_BY_KEY, HOTKEY_DEFINITIONS
from ..personalization_runtime import resolve_committed_asset
from ..services.persona import (
    PERSONA_MAX_PROMPT, PERSONA_PRESETS, PERSONA_STRENGTHS, PersonaConfig,
)
from ..services.pet_settings import PetSettingsService
from ..services.provider_registry import ACCESS_METHODS
from ..services.official_web import (
    BROWSER_MODE_RISK_VERSION,
    BROWSER_MODE_TERMS_READ_DATE,
    OFFICIAL_LOGIN_RISK_VERSION,
    OFFICIAL_LOGIN_TERMS_READ_DATE,
)
from ..theme import GLASS_OPACITY_MIN, readability_scrim_alpha
from ..win32.hotkey import HotkeyConfigError, parse_hotkey
from ..win32.startup import main_startup_enabled, set_main_startup
from ..work_modes import WORK_MODES
from .design.components import (
    Slider,
    AnimatedButton,
    Banner,
    List as DesignList,
    RoundedScrollBar,
    Segmented,
    SmoothScrollArea,
    SwitchRow,
)
from .design.theme import LAYOUT, SHADOW, SPACE
from .design.motion import MotionService
from .design.snapshot import SnapshotOverlay
from .brand_assets import title_logo_pixmap
from .chat.avatar import Avatar
from .design.inputs import AnimatedComboBox, AnimatedLineEdit
from .hotkey_editor import HotkeyEditor
from .large_spinbox import LargeSpinBox
from .selection_options import SelectionGroup, SelectionOption


PAGE_ACCESS = 0
PAGE_HOTKEYS = 1
PAGE_APPEARANCE = 2
PAGE_RECOGNITION = 3
PAGE_PERSONALIZATION = 4
PAGE_PET = 5
PAGE_PERSONA = 6

SETTINGS_NAV_BREAKPOINT = 860

TAB_LABELS = (
    "接入与模式",
    "快捷键",
    "外观",
    "识别、语音与文件",
    "个性化",
    "桌宠",
    "人设",
)

NAV_ICONS = (
    "plug",
    "keyboard",
    "palette",
    "eye",
    "sliders",
    "paw",
    "persona",
)

PAGE_TITLES = TAB_LABELS
PAGE_DESCRIPTIONS = (
    "选择回答来源，配置接口与工作模式。",
    "设置全局快捷键；点击输入框后直接按下组合键。",
    "调整主题、透明度、背景与界面行为。",
    "配置屏幕识别与本地语音输入。",
    "设置软件名称、头像、背景、图标和桌面快捷方式。",
    "连接桌宠，并同步大小、声音与交互行为。",
    "用于 API 回答。保存后从下一次提问生效。",
)


class _GroupTitle(QWidget):
    """Marker consumed by SettingsBodyLayout to start a new card."""

    def __init__(self, text: str) -> None:
        super().__init__()
        self.text = text


class SettingsCardLayout(QVBoxLayout):
    """Card interior: one row per child, with 1 px separators between rows."""

    def __init__(self) -> None:
        super().__init__()
        self.setContentsMargins(0, 0, 0, 0)
        self.setSpacing(0)
        self._has_item = False
        self._last_hint = False

    def _separator(self) -> None:
        line = QFrame()
        line.setObjectName("settingsRowDivider")
        line.setFixedHeight(1)
        super().addWidget(line)

    def addWidget(self, widget, stretch=0, alignment=None):
        hint = isinstance(widget, QLabel) and widget.objectName() == "settingsHint"
        if self._has_item and not hint and not self._last_hint:
            self._separator()
        if alignment is None:
            super().addWidget(widget, stretch)
        else:
            super().addWidget(widget, stretch, alignment)
        if not hint and stretch == 0:
            widget.setMinimumHeight(max(LAYOUT["settingRowMinHeight"],
                                        widget.minimumHeight()))
        self._has_item = True
        self._last_hint = hint

    def addLayout(self, layout, stretch=0):
        if self._has_item and not self._last_hint:
            self._separator()
        super().addLayout(layout, stretch)
        self._has_item = True
        self._last_hint = False


class SettingsBodyLayout(QVBoxLayout):
    """Routes widgets after a group marker into that group's card."""

    def __init__(self) -> None:
        super().__init__()
        self.setContentsMargins(0, 0, 0, 0)
        self.setSpacing(SPACE["gap"])
        self._card: QVBoxLayout | None = None

    def _start_card(self, title: str) -> None:
        holder = QWidget()
        outer = QVBoxLayout(holder)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(8)
        label = QLabel(title)
        label.setObjectName("groupTitle")
        card = QFrame()
        card.setObjectName("SettingsCard")
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        inner = SettingsCardLayout()
        card.setLayout(inner)
        inner.setContentsMargins(SPACE["card"], SPACE["card"],
                                 SPACE["card"], SPACE["card"])
        outer.addWidget(label)
        outer.addWidget(card)
        if os.environ.get("NAIWA_PREVIEW_DIRECTION") == "B":
            effect = QGraphicsDropShadowEffect(card)
            effect.setBlurRadius(SHADOW["blur"])
            effect.setOffset(0, SHADOW["offsetY"])
            color = QColor(SHADOW["color"])
            effect.setColor(color)
            card.setGraphicsEffect(effect)
        super().addWidget(holder)
        self._card = inner

    def addWidget(self, widget, stretch=0, alignment=None):
        if isinstance(widget, _GroupTitle):
            self._start_card(widget.text)
            return
        if self._card is not None:
            if alignment is None:
                self._card.addWidget(widget, stretch)
            else:
                self._card.addWidget(widget, stretch, alignment)
            return
        if alignment is None:
            super().addWidget(widget, stretch)
        else:
            super().addWidget(widget, stretch, alignment)

    def addLayout(self, layout, stretch=0):
        if self._card is not None:
            self._card.addLayout(layout, stretch)
        else:
            super().addLayout(layout, stretch)

    def addStretch(self, stretch=0):
        super().addStretch(stretch)


class KeyboardTabBar(QTabBar):
    """Tab bar with scroll fallback and explicit keyboard cycling."""

    def keyPressEvent(self, event: QKeyEvent) -> None:
        modifiers = event.modifiers()
        if event.key() == Qt.Key.Key_Tab and (
            modifiers & Qt.KeyboardModifier.ControlModifier
        ):
            direction = (
                -1
                if modifiers & Qt.KeyboardModifier.ShiftModifier
                else 1
            )
            self.setCurrentIndex(
                (self.currentIndex() + direction) % self.count()
            )
            event.accept()
            return
        super().keyPressEvent(event)


@dataclass(frozen=True)
class SettingsValues:
    api_key: str
    access_method: str
    work_mode: str
    base_url: str
    model: str
    timeout_seconds: int
    hotkeys: dict[str, str]
    image_max_edge: int
    auto_send_screenshot: bool
    no_focus_mode: bool
    opacity: float
    acrylic_enabled: bool
    assistant_ball_persistent: bool
    assistant_auto_hide_seconds: int
    assistant_ball_size: int
    screen_recognition_auto_send: bool
    screen_recognition_prompt: str
    screen_recognition_image_max_edge: int
    screen_recognition_consent_version: int
    voice_enabled: bool = DEFAULT_VOICE_ENABLED
    voice_auto_listen: bool = DEFAULT_VOICE_AUTO_LISTEN
    voice_auto_send: bool = DEFAULT_VOICE_AUTO_SEND
    voice_language: str = DEFAULT_VOICE_LANGUAGE
    voice_microphone_device: str = ""
    voice_silence_seconds: float = DEFAULT_VOICE_SILENCE_SECONDS
    voice_max_record_seconds: int = DEFAULT_VOICE_MAX_RECORD_SECONDS
    voice_start_tone_enabled: bool = DEFAULT_VOICE_START_TONE_ENABLED
    voice_consent_version: int = 0
    official_login_consent_version: int = 0
    official_login_terms_read_date: str = ""
    official_login_consent_at: str = ""
    browser_mode_consent_version: int = 0
    browser_mode_terms_read_date: str = ""
    browser_mode_consent_at: str = ""
    browser_clipboard_auto_clear_enabled: bool = True
    browser_clipboard_clear_seconds: int = 60
    browser_screen_capture_consent_version: int = 0
    browser_voice_consent_version: int = 0
    persona: PersonaConfig = field(default_factory=PersonaConfig)
    quick_follow_work_mode: bool = False
    personalization: PersonalizationConfig = field(
        default_factory=PersonalizationConfig
    )
    theme: str = "system"
    motion_mode: str = "system"
    control_emphasis: str = "更轻"
    attachment_token_budget: int = 48000

    @property
    def hotkey(self) -> str:
        return self.hotkeys["chat"]

    @property
    def screenshot_hotkey(self) -> str:
        return self.hotkeys["screenshot"]


class SettingsPanel(QWidget):
    save_requested = Signal()
    back_requested = Signal()
    opacity_preview = Signal(float)
    attachment_consent_revoked = Signal()
    hotkey_recording_started = Signal()
    hotkey_recording_finished = Signal()
    assistant_ball_size_preview = Signal(int)
    screen_consent_revoked = Signal()
    voice_consent_revoked = Signal()
    voice_model_download_requested = Signal()
    voice_model_import_requested = Signal()
    background_select_requested = Signal()
    icon_select_requested = Signal(str)
    backgrounds_icons_same_requested = Signal()
    reset_personalization_requested = Signal(str)
    create_shortcut_requested = Signal()
    delete_shortcut_requested = Signal()
    personalization_preview = Signal(object)
    access_method_requested = Signal(str)
    official_component_import_zip_requested = Signal()
    official_component_import_folder_requested = Signal()
    official_login_requested = Signal()
    official_risk_read_requested = Signal()
    official_consent_revoked = Signal()
    browser_mode_requested = Signal()
    browser_risk_read_requested = Signal()
    browser_consent_revoked = Signal()
    browser_screen_consent_revoked = Signal()
    browser_voice_consent_revoked = Signal()
    theme_preview = Signal(str)
    motion_preview = Signal(str)
    emphasis_preview = Signal(str)
    page_changed = Signal(int)
    nav_mode_changed = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._acrylic_desired_enabled = True
        self._hotkeys_valid = True
        self._screen_consent_granted = False
        self._voice_consent_granted = False
        self._loading_personalization = False
        self._loading_settings = False
        self._official_component_installed = False
        self._official_consent_current = False
        self._official_login_consent_version = 0
        self._official_login_terms_read_date = ""
        self._official_login_consent_at = ""
        self._browser_mode_consent_version = 0
        self._browser_mode_terms_read_date = ""
        self._browser_mode_consent_at = ""
        self._browser_clipboard_auto_clear_enabled = True
        self._browser_clipboard_clear_seconds = 60
        self._browser_screen_capture_consent_version = 0
        self._browser_voice_consent_version = 0
        self._browser_consent_current = False
        self._browser_chromium_version = ""
        self._app_icon_asset_id = ""
        self._title_logo_asset_id = ""
        self._title_logo_preview_path = ""
        self._user_avatar_asset_id = ""
        self._naiwa_avatar_asset_id = ""
        self._user_avatar_preview_path = ""
        self._naiwa_avatar_preview_path = ""
        self._ball_image_asset_id = ""
        self._background_asset_id = ""
        self._scrim_labels: list[QLabel] = []
        self.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Ignored,
        )

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self._syncing = False
        self._page_overlay = None
        self._last_page_switch = 0.0
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self.nav_panel = QWidget()
        self.nav_panel.setObjectName("SettingsNavPanel")
        self.nav_panel.setFixedWidth(240)
        self.nav_panel.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        nav_layout = QVBoxLayout(self.nav_panel)
        nav_layout.setContentsMargins(24, 24, 24, 16)
        nav_layout.setSpacing(12)
        nav_title = QLabel("设置")
        nav_title.setObjectName("settingsTitle")
        nav_layout.addWidget(nav_title)
        self.nav = DesignList(
            list(TAB_LABELS), icons=list(NAV_ICONS), sliding=True
        )
        self.nav.setObjectName("SettingsNav")
        self.nav.setFixedWidth(192)
        self.nav.setCurrentRow(PAGE_ACCESS)
        nav_layout.addWidget(self.nav, 1)
        content = QVBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(0)
        self.tabs_row = QWidget()
        tabs_row_layout = QHBoxLayout(self.tabs_row)
        tabs_row_layout.setContentsMargins(16, 8, 16, 0)
        tabs_row_layout.setSpacing(0)
        self.tabs = KeyboardTabBar()
        self.tabs.setObjectName("settingsTabs")
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setElideMode(Qt.TextElideMode.ElideNone)
        self.tabs.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.tabs.setAccessibleName("设置页导航")
        for label in TAB_LABELS:
            self.tabs.addTab(label)
        tabs_row_layout.addWidget(self.tabs)
        self.tabs_row.hide()

        self.page_stack = QStackedWidget()
        self.page_stack.setObjectName("settingsPages")
        self.scroll_areas: dict[int, QScrollArea] = {}
        self._page_columns: dict[int, QWidget] = {}
        self.page_stack.addWidget(self._build_access_page())
        self.page_stack.addWidget(self._build_hotkey_page())
        self.page_stack.addWidget(self._build_appearance_page())
        self.page_stack.addWidget(self._build_screen_recognition_page())
        self.page_stack.addWidget(self._build_personalization_page())
        self.page_stack.addWidget(self._build_pet_page())
        self.page_stack.addWidget(self._build_persona_page())
        self._wrap_hint_labels()
        content.addWidget(self.tabs_row)
        content.addWidget(self.page_stack, 1)
        body.addLayout(content, 1)
        outer.addLayout(body, 1)

        self.status_label = QLabel()
        self.status_label.setObjectName("settingsStatus")
        self.status_label.setWordWrap(True)
        self.status_label.hide()
        content.addWidget(self.status_label)

        footer = QWidget()
        footer.setObjectName("settingsFooter")
        footer.setFixedHeight(64)
        footer.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        buttons = QHBoxLayout(footer)
        buttons.setContentsMargins(24, 12, 24, 12)
        self.back_button = AnimatedButton("返回")
        self.back_button.setObjectName("secondaryButton")
        self.back_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_button.clicked.connect(self.back_requested.emit)
        self.save_button = AnimatedButton("保存")
        self.save_button.setObjectName("sendButton")
        self.save_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_button.clicked.connect(self.save_requested.emit)
        buttons.addWidget(self.back_button)
        buttons.addStretch()
        buttons.addWidget(self.save_button)
        content.addWidget(footer)
        QWidget.setTabOrder(self.back_button, self.save_button)

        self.nav.currentRowChanged.connect(self._select_page)
        self.tabs.currentChanged.connect(self._select_page)
        self.page_stack.currentChanged.connect(self._select_page)
        self._select_page(PAGE_ACCESS)
        self.scroll_area = self.scroll_areas[PAGE_APPEARANCE]
        self._update_tab_scroll_mode()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_nav_mode()
        self._update_page_widths()
        self._update_tab_scroll_mode()

    def _update_page_widths(self) -> None:
        available = max(280, self.width() - SPACE["page"] * 2 - 10)
        width = min(LAYOUT["contentMaxWidth"], available)
        for column in self._page_columns.values():
            column.setFixedWidth(width)

    def _wrap_hint_labels(self) -> None:
        for scroll in self.scroll_areas.values():
            for label in scroll.findChildren(QLabel, "settingsHint"):
                if label.isHidden() or not label.text().strip():
                    continue
                parent = label.parentWidget()
                layout = parent.layout() if parent is not None else None
                if not isinstance(layout, SettingsCardLayout):
                    continue
                index = layout.indexOf(label)
                if index < 0:
                    continue
                layout.removeWidget(label)
                frame = Banner.wrap(label, well=True)
                layout.insertWidget(index, frame)

    def _select_page(self, index: int) -> None:
        if self._syncing or index < 0:
            return
        now = time.monotonic()
        animate = (
            self.isVisible()
            and MotionService.instance().multiplier > 0.0
            and now - self._last_page_switch > 0.15
        )
        self._last_page_switch = now
        if not animate:
            self._apply_page(index)
            return
        overlay = self._page_overlay
        if overlay is not None:
            overlay.deleteLater()
            self._page_overlay = None
        snapshot = self.grab()
        self._apply_page(index)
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
            "settings-page-fade", 0.0,
            lambda value: overlay.set_opacity(1.0 - value),
            duration_key="base", easing="enter", start=1.0,
            done=finish,
        )

    def _apply_page(self, index: int) -> None:
        self._syncing = True
        self.tabs.setCurrentIndex(index)
        self.page_stack.setCurrentIndex(index)
        self.nav.setCurrentRow(index)
        self._syncing = False
        if self.nav_panel.isVisible():
            self.nav.setFocus()
        elif self.tabs_row.isVisible():
            self.tabs.setFocus()
        self.page_changed.emit(index)
        if index == PAGE_PET:
            self.refresh_pet_page()

    def _update_nav_mode(self) -> None:
        window = self.window()
        width = window.width() if window is not None else self.width()
        narrow = width < SETTINGS_NAV_BREAKPOINT
        self.nav_panel.setVisible(not narrow)
        self.tabs_row.setVisible(narrow)
        self.nav_mode_changed.emit(narrow)

    def _update_tab_scroll_mode(self) -> None:
        available = max(1, self.tabs.width())
        required = sum(
            self.tabs.tabSizeHint(index).width()
            for index in range(self.tabs.count())
        )
        self.tabs.setUsesScrollButtons(required > available)

    def _build_access_page(self) -> QScrollArea:
        scroll, layout = self._new_page(PAGE_ACCESS)
        layout.addWidget(self._group_title("接入方式"))
        access_options = tuple(
            SelectionOption(
                key=definition.key,
                label=definition.label,
                enabled=definition.enabled,
                subtitle=(
                    "已停用"
                    if definition.key == "official_login"
                    else "独立浏览器 · 不读取页面"
                    if definition.key == "official_browser"
                    else "当前可用"
                ),
                unavailable_reason=definition.unavailable_reason,
            )
            for definition in ACCESS_METHODS
        )
        self.access_selection = SelectionGroup(
            access_options,
            vertical=True,
        )
        self.access_selection.set_selected(DEFAULT_ACCESS_METHOD)
        self.access_selection.changed.connect(
            self._access_selection_changed
        )
        layout.addWidget(self.access_selection)

        layout.addWidget(self._group_title("实验性官网组件"))
        official_intro = QLabel(
            "官网浏览器使用独立可选组件，主程序不会加载 "
            "QtWebEngine。组件必须由本机构建并手动导入，不接受联网下载。"
        )
        official_intro.setObjectName("settingsHint")
        official_intro.setWordWrap(True)
        layout.addWidget(official_intro)
        self.official_component_status_label = QLabel(
            "实验性官网组件尚未导入。"
        )
        self.official_component_status_label.setObjectName("settingsHint")
        self.official_component_status_label.setWordWrap(True)
        layout.addWidget(self.official_component_status_label)

        component_buttons = QHBoxLayout()
        component_buttons.setSpacing(6)
        self.official_import_zip_button = QToolButton()
        self.official_import_zip_button.setObjectName("secondaryButton")
        self.official_import_zip_button.setText("导入组件 ZIP")
        self.official_import_zip_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.official_import_zip_button.clicked.connect(
            self.official_component_import_zip_requested.emit
        )
        self.official_import_folder_button = QToolButton()
        self.official_import_folder_button.setObjectName("secondaryButton")
        self.official_import_folder_button.setText("导入组件文件夹")
        self.official_import_folder_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.official_import_folder_button.clicked.connect(
            self.official_component_import_folder_requested.emit
        )
        component_buttons.addWidget(self.official_import_zip_button)
        component_buttons.addWidget(self.official_import_folder_button)
        component_buttons.addStretch(1)
        layout.addLayout(component_buttons)

        login_buttons = QHBoxLayout()
        login_buttons.setSpacing(6)
        self.official_login_button = AnimatedButton("打开官网登录面板")
        self.official_login_button.setObjectName("sendButton")
        self.official_login_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.official_login_button.clicked.connect(
            self.official_login_requested.emit
        )
        self.official_risk_button = QToolButton()
        self.official_risk_button.setObjectName("secondaryButton")
        self.official_risk_button.setText("查看风险说明")
        self.official_risk_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.official_risk_button.clicked.connect(
            self.official_risk_read_requested.emit
        )
        login_buttons.addWidget(self.official_login_button)
        login_buttons.addWidget(self.official_risk_button)
        login_buttons.addStretch(1)
        layout.addLayout(login_buttons)
        self.official_revoke_button = AnimatedButton(
            "撤销同意并清除登录数据"
        )
        self.official_revoke_button.setObjectName("secondaryButton")
        self.official_revoke_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.official_revoke_button.clicked.connect(
            self.official_consent_revoked.emit
        )
        layout.addWidget(self.official_revoke_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.set_official_web_state(
            installed=False,
            message="实验性官网组件尚未导入。",
            consent_current=False,
        )

        layout.addWidget(
            self._group_title("DeepSeek 官网（浏览器模式）")
        )
        browser_intro = QLabel(
            "只提供浏览器显示和普通鼠标键盘操作。软件不注入脚本、不读取"
            "页面或 Cookie、不自动粘贴或发送；截图和语音结果只复制到"
            "系统剪贴板。"
        )
        browser_intro.setObjectName("settingsHint")
        browser_intro.setWordWrap(True)
        layout.addWidget(browser_intro)
        browser_login_hint = QLabel(
            "当前版本内嵌窗口可用：手机号、微信扫码。"
            "内嵌窗口不支持 Apple 登录；Apple 会跳转到 appleid.apple.com，"
            "当前会交给系统默认浏览器。"
        )
        browser_login_hint.setObjectName("settingsHint")
        browser_login_hint.setWordWrap(True)
        layout.addWidget(browser_login_hint)
        self.browser_status_label = QLabel(
            "接受浏览器模式风险说明并导入组件后才能使用。"
        )
        self.browser_status_label.setObjectName("settingsHint")
        self.browser_status_label.setWordWrap(True)
        layout.addWidget(self.browser_status_label)
        self.browser_chromium_label = QLabel(
            "内嵌 Chromium 版本：启动浏览器后显示"
        )
        self.browser_chromium_label.setObjectName("settingsHint")
        self.browser_chromium_label.setWordWrap(True)
        layout.addWidget(self.browser_chromium_label)
        browser_buttons = QHBoxLayout()
        browser_buttons.setSpacing(6)
        self.browser_open_button = AnimatedButton("打开官网浏览器")
        self.browser_open_button.setObjectName("sendButton")
        self.browser_open_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.browser_open_button.clicked.connect(
            self.browser_mode_requested.emit
        )
        self.browser_risk_button = QToolButton()
        self.browser_risk_button.setObjectName("secondaryButton")
        self.browser_risk_button.setText("查看浏览器风险")
        self.browser_risk_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.browser_risk_button.clicked.connect(
            self.browser_risk_read_requested.emit
        )
        browser_buttons.addWidget(self.browser_open_button)
        browser_buttons.addWidget(self.browser_risk_button)
        browser_buttons.addStretch(1)
        layout.addLayout(browser_buttons)
        self.browser_revoke_button = AnimatedButton(
            "撤销浏览器同意并清除登录数据"
        )
        self.browser_revoke_button.setObjectName("secondaryButton")
        self.browser_revoke_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.browser_revoke_button.clicked.connect(
            self.browser_consent_revoked.emit
        )
        layout.addWidget(self.browser_revoke_button, 0, Qt.AlignmentFlag.AlignLeft)
        self._update_browser_controls()

        layout.addWidget(self._group_title("API 配置"))
        form = QVBoxLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(0)
        first_field = True

        def add_field(label_text: str, field: QWidget) -> None:
            nonlocal first_field
            if not first_field:
                line = QFrame()
                line.setObjectName("settingsRowDivider")
                line.setFixedHeight(1)
                form.addWidget(line)
            row = QWidget()
            row.setMinimumHeight(LAYOUT["settingRowMinHeight"])
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(16)
            label = QLabel(label_text)
            label.setObjectName("settingsFieldLabel")
            self._scrim_labels.append(label)
            field.setMinimumWidth(280)
            field.setMaximumWidth(320)
            row_layout.addWidget(label, 1)
            row_layout.addWidget(field, 0, Qt.AlignmentFlag.AlignRight)
            form.addWidget(row)
            first_field = False

        self.api_key_edit = AnimatedLineEdit()
        self.api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_edit.setPlaceholderText("填写自己的 API Key")
        self.key_toggle_button = QToolButton()
        self.key_toggle_button.setObjectName("secondaryButton")
        self.key_toggle_button.setText("显示")
        self.key_toggle_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.key_toggle_button.clicked.connect(self._toggle_key_visibility)
        key_row = QWidget()
        key_layout = QHBoxLayout(key_row)
        key_layout.setContentsMargins(0, 0, 0, 0)
        key_layout.setSpacing(6)
        key_layout.addWidget(self.api_key_edit, 1)
        key_layout.addWidget(self.key_toggle_button)

        self.base_url_edit = AnimatedLineEdit()
        self.base_url_edit.setPlaceholderText("https://api.deepseek.com")
        self.base_url_edit.setReadOnly(True)
        self.base_url_edit.setToolTip("1.0.0 起固定为 DeepSeek 官方 API 地址")
        self.model_edit = AnimatedLineEdit()
        self.model_edit.setPlaceholderText("deepseek-flash")
        self.timeout_spin = LargeSpinBox()
        self.timeout_spin.setObjectName("largeSpinBox")
        self.timeout_spin.setRange(1, 300)
        self.timeout_spin.setSuffix(" 秒")

        add_field("API Key", key_row)
        add_field("Base URL", self.base_url_edit)
        add_field("模型名", self.model_edit)
        add_field("超时", self.timeout_spin)
        layout.addLayout(form)

        layout.addWidget(self._group_title("工作模式"))
        mode_options = tuple(
            SelectionOption(
                key=definition.key,
                label=definition.label,
                enabled=definition.enabled,
                subtitle="当前可用" if definition.enabled else "即将支持",
                unavailable_reason=definition.unavailable_reason,
            )
            for definition in WORK_MODES
        )
        self.work_mode_selection = SelectionGroup(mode_options)
        self.work_mode_selection.set_selected(DEFAULT_WORK_MODE)
        self.work_mode_selection.changed.connect(
            lambda _key: self._update_assistant_controls()
        )
        layout.addWidget(self.work_mode_selection)

        layout.addWidget(self._group_title("助手显示"))
        self.assistant_ball_persistent_checkbox = SwitchRow(
            "进入助手模式时默认显示悬浮球"
        )
        layout.addWidget(self.assistant_ball_persistent_checkbox)
        ball_visibility_hint = QLabel(
            "关闭后仍可按助手唤出键提问；显示/隐藏快捷键只临时改变"
            "本次运行中的球显示状态。"
        )
        ball_visibility_hint.setObjectName("settingsHint")
        ball_visibility_hint.setWordWrap(True)
        layout.addWidget(ball_visibility_hint)

        ball_size_label = QLabel("悬浮球大小")
        ball_size_label.setObjectName("settingsFieldLabel")
        self._scrim_labels.append(ball_size_label)
        layout.addWidget(ball_size_label)
        ball_size_row = QWidget()
        ball_size_layout = QHBoxLayout(ball_size_row)
        ball_size_layout.setContentsMargins(0, 0, 0, 0)
        ball_size_layout.setSpacing(8)
        self.assistant_ball_size_slider = Slider()
        self.assistant_ball_size_slider.setRange(
            MIN_ASSISTANT_BALL_SIZE,
            MAX_ASSISTANT_BALL_SIZE,
        )
        self.assistant_ball_size_slider.setValue(
            DEFAULT_ASSISTANT_BALL_SIZE
        )
        self.assistant_ball_size_value_label = QLabel(
            f"{DEFAULT_ASSISTANT_BALL_SIZE} px"
        )
        self.assistant_ball_size_value_label.setMinimumWidth(58)
        self.assistant_ball_size_reset_button = QToolButton()
        self.assistant_ball_size_reset_button.setObjectName(
            "hotkeyResetButton"
        )
        self.assistant_ball_size_reset_button.setText("恢复默认")
        self.assistant_ball_size_reset_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.assistant_ball_size_slider.valueChanged.connect(
            self._ball_size_changed
        )
        self.assistant_ball_size_reset_button.clicked.connect(
            lambda: self.assistant_ball_size_slider.setValue(
                DEFAULT_ASSISTANT_BALL_SIZE
            )
        )
        ball_size_layout.addWidget(self.assistant_ball_size_slider, 1)
        ball_size_layout.addWidget(self.assistant_ball_size_value_label)
        ball_size_layout.addWidget(self.assistant_ball_size_reset_button)
        layout.addWidget(ball_size_row)

        self.assistant_auto_hide_spin = LargeSpinBox()
        self.assistant_auto_hide_spin.setObjectName("largeSpinBox")
        self.assistant_auto_hide_spin.setRange(5, 600)
        self.assistant_auto_hide_spin.setSingleStep(5)
        self.assistant_auto_hide_spin.setSuffix(" 秒")
        auto_hide_label = QLabel("气泡无操作自动收起")
        auto_hide_label.setObjectName("settingsFieldLabel")
        self._scrim_labels.append(auto_hide_label)
        layout.addWidget(auto_hide_label)
        layout.addWidget(self.assistant_auto_hide_spin)
        self._update_assistant_controls()
        layout.addStretch()
        return scroll

    def _build_hotkey_page(self) -> QScrollArea:
        scroll, layout = self._new_page(PAGE_HOTKEYS)
        layout.addWidget(self._group_title("全局快捷键"))
        intro = QLabel(
            "点击输入框后直接按下组合键。必须包含 "
            "Ctrl、Alt、Shift 或 Win 中至少一个修饰键。"
        )
        intro.setObjectName("settingsHint")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        self.hotkey_editors: dict[str, HotkeyEditor] = {}
        for definition in HOTKEY_DEFINITIONS:
            editor = HotkeyEditor(definition.default, self)
            editor.recorded.connect(
                lambda _text: self._validate_hotkey_editors()
            )
            editor.invalid_input.connect(self._handle_hotkey_invalid)
            editor.recording_started.connect(
                self.hotkey_recording_started.emit
            )
            editor.recording_finished.connect(
                self.hotkey_recording_finished.emit
            )
            if not definition.implemented:
                editor.set_coming_soon("将在后续阶段实现")
            elif definition.key in {"chat", "screenshot"}:
                editor.availability_label.setText(
                    "搜题模式和官网浏览器模式下生效"
                )
                editor.availability_label.show()
            elif definition.key == "ball_visibility":
                editor.availability_label.setText(
                    "仅全局助手模式下生效；浏览器接入时不生效"
                )
                editor.availability_label.show()
            elif definition.key == "assistant":
                editor.availability_label.setText(
                    "仅全局助手模式下生效；浏览器接入时不生效"
                )
                editor.availability_label.show()
            elif definition.key == "screen_recognition":
                editor.availability_label.setText(
                    "两种接入方式和工作模式下都可使用"
                )
                editor.availability_label.show()
            self.hotkey_editors[definition.key] = editor
            layout.addWidget(self._setting_row(definition.label, editor, 300))

        self.hotkey_editor = self.hotkey_editors["chat"]
        self.screenshot_hotkey_editor = self.hotkey_editors["screenshot"]
        self.hotkey_edit = self.hotkey_editor.recorder
        self.screenshot_hotkey_edit = self.screenshot_hotkey_editor.recorder
        layout.addStretch()
        return scroll

    def _build_appearance_page(self) -> QScrollArea:
        scroll, layout = self._new_page(PAGE_APPEARANCE)
        layout.addWidget(self._group_title("外观与行为"))

        self.image_max_edge_spin = LargeSpinBox()
        self.image_max_edge_spin.setObjectName("largeSpinBox")
        self.image_max_edge_spin.setRange(512, 4096)
        self.image_max_edge_spin.setSingleStep(100)
        self.image_max_edge_spin.setSuffix(" px")

        self.opacity_slider = Slider()
        self.opacity_slider.setRange(round(GLASS_OPACITY_MIN * 100), 100)
        self.opacity_value_label = QLabel(
            f"{round(GLASS_OPACITY_MIN * 100)}%"
        )
        self.opacity_value_label.setMinimumWidth(44)
        self.opacity_slider.valueChanged.connect(
            lambda value: self.opacity_value_label.setText(f"{value}%")
        )
        self.opacity_slider.valueChanged.connect(
            lambda value: self.opacity_preview.emit(value / 100)
        )
        opacity_row = QWidget()
        opacity_layout = QHBoxLayout(opacity_row)
        opacity_layout.setContentsMargins(0, 0, 0, 0)
        opacity_layout.addWidget(self.opacity_slider, 1)
        opacity_layout.addWidget(self.opacity_value_label)

        self.theme_segmented = Segmented(["浅色", "深色", "跟随系统"])
        self.theme_segmented.changed.connect(
            lambda index: self.theme_preview.emit(
                ("light", "dark", "system")[index]
            )
        )
        layout.addWidget(self._setting_row("主题", self.theme_segmented, 420))
        self.motion_segmented = Segmented(["跟随系统", "开启", "关闭"])
        self.motion_segmented.changed.connect(
            lambda index: self.motion_preview.emit(
                ("system", "on", "off")[index]
            )
        )
        layout.addWidget(self._setting_row("界面动画", self.motion_segmented, 420))
        self.emphasis_segmented = Segmented(["轻", "更轻", "极淡"])
        self.emphasis_segmented.changed.connect(
            lambda index: self.emphasis_preview.emit(
                ("轻", "更轻", "极淡")[index]
            )
        )
        layout.addWidget(self._setting_row("控件强度", self.emphasis_segmented, 420))
        layout.addWidget(self._setting_row("图片长边", self.image_max_edge_spin))
        layout.addWidget(self._setting_row("透明度", opacity_row))

        self.auto_send_checkbox = SwitchRow("截图确定后自动发送")
        self.no_focus_checkbox = SwitchRow(
            "不抢焦点（点击“输入”后编辑）"
        )
        self.acrylic_checkbox = SwitchRow("系统毛玻璃（Acrylic）")
        self.acrylic_checkbox.setToolTip(
            "系统材质不可用时会显示原因并使用 Qt 自绘玻璃。"
        )
        self.acrylic_checkbox.toggled.connect(
            self._remember_acrylic_preference
        )
        self.acrylic_status_label = QLabel()
        self.acrylic_status_label.setObjectName("settingsHint")
        self.acrylic_status_label.setWordWrap(True)
        self.acrylic_status_label.hide()
        layout.addWidget(self.auto_send_checkbox)
        layout.addWidget(self.no_focus_checkbox)
        layout.addWidget(self.acrylic_checkbox)
        layout.addWidget(self.acrylic_status_label)

        layout.addStretch()
        return scroll

    def _build_screen_recognition_page(self) -> QScrollArea:
        scroll, layout = self._new_page(PAGE_RECOGNITION)
        layout.addWidget(self._group_title("一键识别屏幕"))
        intro = QLabel(
            "按快捷键后只截取鼠标所在屏幕一次。截图仅保存在内存中，"
            "确认隐私说明后才会启用。"
        )
        intro.setObjectName("settingsHint")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        self.screen_auto_send_checkbox = SwitchRow(
            "按键后直接发送"
        )
        self.screen_auto_send_checkbox.setToolTip(
            "关闭时先显示缩略图和可编辑提示词。"
        )
        layout.addWidget(self.screen_auto_send_checkbox)

        self.screen_image_max_edge_spin = LargeSpinBox()
        self.screen_image_max_edge_spin.setObjectName("largeSpinBox")
        self.screen_image_max_edge_spin.setRange(512, 4096)
        self.screen_image_max_edge_spin.setSingleStep(128)
        self.screen_image_max_edge_spin.setSuffix(" px")
        self.screen_image_max_edge_spin.setValue(
            DEFAULT_SCREEN_RECOGNITION_IMAGE_MAX_EDGE
        )
        layout.addWidget(
            self._setting_row("屏幕识别图片长边", self.screen_image_max_edge_spin)
        )

        self.screen_prompt_edit = QPlainTextEdit()
        self.screen_prompt_edit.setObjectName("screenPromptEdit")
        self.screen_prompt_edit.setPlaceholderText(
            DEFAULT_SCREEN_RECOGNITION_PROMPT
        )
        self.screen_prompt_edit.setMinimumHeight(116)
        self.screen_prompt_edit.setPlainText(
            DEFAULT_SCREEN_RECOGNITION_PROMPT
        )
        layout.addWidget(
            self._setting_row("预设提示词", self.screen_prompt_edit, 480)
        )
        self.screen_prompt_reset_button = QToolButton()
        self.screen_prompt_reset_button.setObjectName(
            "hotkeyResetButton"
        )
        self.screen_prompt_reset_button.setText("恢复默认提示词")
        self.screen_prompt_reset_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.screen_prompt_reset_button.clicked.connect(
            lambda: self.screen_prompt_edit.setPlainText(
                DEFAULT_SCREEN_RECOGNITION_PROMPT
            )
        )
        layout.addWidget(self.screen_prompt_reset_button)

        layout.addWidget(self._group_title("隐私同意"))
        privacy = QLabel(
            "截图会发送给 DeepSeek。屏幕上如果有密码、验证码、聊天记录或"
            "其他隐私内容，请不要使用一键屏幕识别。"
        )
        privacy.setObjectName("settingsHint")
        privacy.setWordWrap(True)
        layout.addWidget(privacy)
        self.screen_consent_label = QLabel()
        self.screen_consent_label.setObjectName("settingsHint")
        self.screen_consent_label.setWordWrap(True)
        layout.addWidget(self.screen_consent_label)
        self.screen_revoke_button = AnimatedButton("撤销同意")
        self.screen_revoke_button.setObjectName("secondaryButton")
        self.screen_revoke_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.screen_revoke_button.clicked.connect(
            self._revoke_screen_consent
        )
        layout.addWidget(self.screen_revoke_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.set_screen_consent_state(False)

        layout.addWidget(self._group_title("浏览器模式隐私同意"))
        browser_privacy = QLabel(
            "浏览器模式下，截图只复制到系统剪贴板，不经本软件发送。"
            "你自己在官网页面粘贴并发送后，图片会进入 DeepSeek。"
            "语音转写也只在本地完成后复制到剪贴板。"
        )
        browser_privacy.setObjectName("settingsHint")
        browser_privacy.setWordWrap(True)
        layout.addWidget(browser_privacy)
        self.browser_screen_consent_label = QLabel()
        self.browser_screen_consent_label.setObjectName("settingsHint")
        self.browser_screen_consent_label.setWordWrap(True)
        layout.addWidget(self.browser_screen_consent_label)
        self.browser_screen_revoke_button = AnimatedButton(
            "撤销浏览器截图复制同意"
        )
        self.browser_screen_revoke_button.setObjectName("secondaryButton")
        self.browser_screen_revoke_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.browser_screen_revoke_button.clicked.connect(
            self.browser_screen_consent_revoked.emit
        )
        layout.addWidget(self.browser_screen_revoke_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.browser_voice_consent_label = QLabel()
        self.browser_voice_consent_label.setObjectName("settingsHint")
        self.browser_voice_consent_label.setWordWrap(True)
        layout.addWidget(self.browser_voice_consent_label)
        self.browser_voice_revoke_button = AnimatedButton(
            "撤销浏览器语音复制同意"
        )
        self.browser_voice_revoke_button.setObjectName("secondaryButton")
        self.browser_voice_revoke_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.browser_voice_revoke_button.clicked.connect(
            self.browser_voice_consent_revoked.emit
        )
        layout.addWidget(self.browser_voice_revoke_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.set_browser_screen_consent_state(False)
        self.set_browser_voice_consent_state(False)

        layout.addWidget(self._group_title("语音提问（本地离线）"))
        voice_intro = QLabel(
            "音频只在内存中处理，不写盘，也不会离开这台电脑。"
            "必须先安装本地 SenseVoice 模型。"
        )
        voice_intro.setObjectName("settingsHint")
        voice_intro.setWordWrap(True)
        layout.addWidget(voice_intro)

        self.voice_enabled_checkbox = SwitchRow("启用语音")
        layout.addWidget(self.voice_enabled_checkbox)
        self.voice_auto_listen_checkbox = SwitchRow(
            "唤出后自动开始聆听"
        )
        self.voice_auto_send_checkbox = SwitchRow(
            "识别完自动发送"
        )
        self.voice_start_tone_checkbox = SwitchRow(
            "聆听开始时播放轻提示音"
        )
        self.voice_enabled_checkbox.toggled.connect(
            self._update_voice_controls
        )
        layout.addWidget(self.voice_auto_listen_checkbox)
        layout.addWidget(self.voice_auto_send_checkbox)
        layout.addWidget(self.voice_start_tone_checkbox)

        self.microphone_combo = AnimatedComboBox()
        self.microphone_combo.addItem("系统默认输入", "")
        layout.addWidget(self._setting_row("麦克风设备", self.microphone_combo, 360))

        self.voice_language_combo = AnimatedComboBox()
        for key, label in (
            ("zh", "中文"),
            ("auto", "自动"),
            ("en", "English"),
            ("ja", "日本語"),
            ("ko", "한국어"),
            ("yue", "粤语"),
        ):
            self.voice_language_combo.addItem(label, key)
        layout.addWidget(self._setting_row("识别语言", self.voice_language_combo, 320))

        self.voice_silence_spin = QDoubleSpinBox()
        self.voice_silence_spin.setRange(0.3, 5.0)
        self.voice_silence_spin.setDecimals(1)
        self.voice_silence_spin.setSingleStep(0.1)
        self.voice_silence_spin.setSuffix(" 秒")
        self.voice_silence_spin.setValue(DEFAULT_VOICE_SILENCE_SECONDS)
        layout.addWidget(self._setting_row("静音判定", self.voice_silence_spin))
        self.voice_max_record_spin = LargeSpinBox()
        self.voice_max_record_spin.setObjectName("largeSpinBox")
        self.voice_max_record_spin.setRange(5, 120)
        self.voice_max_record_spin.setSuffix(" 秒")
        self.voice_max_record_spin.setValue(
            DEFAULT_VOICE_MAX_RECORD_SECONDS
        )
        layout.addWidget(self._setting_row("最长录音", self.voice_max_record_spin))

        layout.addWidget(self._group_title("本地模型"))
        self.voice_model_status_label = QLabel("模型未安装")
        self.voice_model_status_label.setObjectName("settingsHint")
        self.voice_model_status_label.setWordWrap(True)
        layout.addWidget(self.voice_model_status_label)
        model_hint = QLabel(
            "模型约 228.4 MiB，不随 exe 打包。只有点击“下载模型”并"
            "再次点击“开始下载”后才会联网。"
        )
        model_hint.setObjectName("settingsHint")
        model_hint.setWordWrap(True)
        layout.addWidget(model_hint)
        model_buttons = QHBoxLayout()
        self.voice_model_download_button = AnimatedButton("下载模型")
        self.voice_model_download_button.setObjectName("sendButton")
        self.voice_model_download_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.voice_model_download_button.clicked.connect(
            self.voice_model_download_requested.emit
        )
        self.voice_model_import_button = QToolButton()
        self.voice_model_import_button.setObjectName("secondaryButton")
        self.voice_model_import_button.setText("手动导入模型文件夹")
        self.voice_model_import_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.voice_model_import_button.clicked.connect(
            self.voice_model_import_requested.emit
        )
        model_buttons.addWidget(self.voice_model_download_button)
        model_buttons.addWidget(self.voice_model_import_button)
        layout.addLayout(model_buttons)

        layout.addWidget(self._group_title("麦克风隐私同意"))
        voice_privacy = QLabel(
            "录音会使用麦克风，但仅在本机内存中交给 SenseVoice 转写，"
            "日志和配置不会保存音频或识别文字。"
        )
        voice_privacy.setObjectName("settingsHint")
        voice_privacy.setWordWrap(True)
        layout.addWidget(voice_privacy)
        self.voice_consent_label = QLabel()
        self.voice_consent_label.setObjectName("settingsHint")
        self.voice_consent_label.setWordWrap(True)
        layout.addWidget(self.voice_consent_label)
        self.voice_revoke_button = AnimatedButton("撤销麦克风同意")
        self.voice_revoke_button.setObjectName("secondaryButton")
        self.voice_revoke_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.voice_revoke_button.clicked.connect(
            self._revoke_voice_consent
        )
        layout.addWidget(self.voice_revoke_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.set_voice_consent_state(False)
        self._update_voice_controls(False)

        layout.addWidget(self._group_title("浏览器剪贴板"))
        clipboard_hint = QLabel(
            "截图和文字复制后会在系统剪贴板中短暂存在。Windows 支持时会"
            "同时标记为不进入剪贴板历史、不上传云剪贴板、不交给剪贴板"
            "监视器处理。自动清除只会删除本软件最后放入且未被替换的内容。"
        )
        clipboard_hint.setObjectName("settingsHint")
        clipboard_hint.setWordWrap(True)
        layout.addWidget(clipboard_hint)
        self.browser_clipboard_auto_clear_checkbox = SwitchRow(
            "复制后自动清除剪贴板"
        )
        self.browser_clipboard_auto_clear_checkbox.setChecked(
            DEFAULT_BROWSER_CLIPBOARD_AUTO_CLEAR
        )
        self.browser_clipboard_auto_clear_checkbox.toggled.connect(
            self._update_browser_clipboard_controls
        )
        layout.addWidget(self.browser_clipboard_auto_clear_checkbox)
        self.browser_clipboard_seconds_spin = LargeSpinBox()
        self.browser_clipboard_seconds_spin.setObjectName("largeSpinBox")
        self.browser_clipboard_seconds_spin.setRange(5, 300)
        self.browser_clipboard_seconds_spin.setSuffix(" 秒")
        self.browser_clipboard_seconds_spin.setValue(
            DEFAULT_BROWSER_CLIPBOARD_CLEAR_SECONDS
        )
        layout.addWidget(self._setting_row("自动清除时间", self.browser_clipboard_seconds_spin))
        self._update_browser_clipboard_controls(
            self.browser_clipboard_auto_clear_checkbox.isChecked()
        )

        layout.addWidget(self._group_title("文件"))
        file_hint = QLabel(
            "附件只在内存中解析，原文件不被修改。文本会随提问发送给 "
            "DeepSeek API；每条最多 5 个文件、每个 20 MiB。日志不记录"
            "文件名、路径或内容。"
        )
        file_hint.setObjectName("settingsHint")
        file_hint.setWordWrap(True)
        layout.addWidget(file_hint)
        self.attachment_token_spin = LargeSpinBox()
        self.attachment_token_spin.setObjectName("largeSpinBox")
        self.attachment_token_spin.setRange(1000, 200000)
        self.attachment_token_spin.setSingleStep(1000)
        self.attachment_token_spin.setSuffix(" tokens")
        self.attachment_token_spin.setValue(48000)
        layout.addWidget(self._setting_row(
            "附件文本预算", self.attachment_token_spin,
            260, "默认 48,000，上限 200,000；超出部分会标记跳过。"))
        self.attachment_consent_label = QLabel("尚未同意：添加文件时会先询问")
        self.attachment_consent_label.setObjectName("settingsHint")
        self.attachment_consent_label.setWordWrap(True)
        layout.addWidget(self.attachment_consent_label)
        self.attachment_revoke_button = AnimatedButton("撤回文件内容同意")
        self.attachment_revoke_button.setObjectName("secondaryButton")
        self.attachment_revoke_button.setEnabled(False)
        self.attachment_revoke_button.clicked.connect(
            self.attachment_consent_revoked.emit)
        layout.addWidget(
            self.attachment_revoke_button, 0,
            Qt.AlignmentFlag.AlignLeft)

        layout.addStretch()
        return scroll

    def set_attachment_consent(self, version: int) -> None:
        consented = int(version) >= 1
        self.attachment_consent_label.setText(
            "已同意：文件文本可随本次提问发送给 DeepSeek API"
            if consented else "尚未同意：添加文件时会先询问"
        )
        self.attachment_revoke_button.setEnabled(consented)

    def _build_personalization_page(self) -> QScrollArea:
        scroll, layout = self._new_page(PAGE_PERSONALIZATION)
        layout.addWidget(self._group_title("名称"))
        self.interface_name_edit = AnimatedLineEdit()
        self.interface_name_edit.setMaxLength(MAX_INTERFACE_NAME_LENGTH)
        self.interface_name_edit.setPlaceholderText("超级奶蛙助手")
        layout.addWidget(self._setting_row(
            "界面名称",
            self.interface_name_edit,
            360,
            f"显示在标题栏，最多 {MAX_INTERFACE_NAME_LENGTH} 个字符；留空恢复默认。",
        ))
        self.software_name_edit = AnimatedLineEdit()
        self.software_name_edit.setMaxLength(MAX_SOFTWARE_NAME_LENGTH)
        self.software_name_edit.setPlaceholderText("奶蛙的荣光")
        layout.addWidget(self._setting_row(
            "软件名称",
            self.software_name_edit,
            360,
            f"用于托盘、任务栏活动窗口、关于和弹窗，最多 "
            f"{MAX_SOFTWARE_NAME_LENGTH} 个字符；留空恢复默认。",
        ))

        layout.addWidget(self._group_title("背景"))
        self.background_status_label = QLabel("使用主题默认背景")
        self.background_status_label.setObjectName("settingsHint")
        self.background_status_label.setWordWrap(True)
        layout.addWidget(self.background_status_label)
        background_buttons = QWidget()
        background_button_layout = QHBoxLayout(background_buttons)
        background_button_layout.setContentsMargins(0, 0, 0, 0)
        background_button_layout.setSpacing(8)
        self.background_select_button = AnimatedButton("选择背景图")
        self.background_select_button.setObjectName("sendButton")
        self.background_select_button.clicked.connect(
            self.background_select_requested.emit
        )
        self.background_reset_button = QToolButton()
        self.background_reset_button.setObjectName("secondaryButton")
        self.background_reset_button.setText("恢复默认背景")
        self.background_reset_button.clicked.connect(
            lambda: self.reset_personalization_requested.emit("background")
        )
        background_button_layout.addWidget(self.background_select_button)
        background_button_layout.addWidget(self.background_reset_button)
        background_button_layout.addStretch(1)
        layout.addWidget(self._setting_row("背景图片", background_buttons, 360))

        self.background_mode_combo = AnimatedComboBox()
        self.background_mode_combo.addItem("填充（等比裁剪）", "cover")
        self.background_mode_combo.addItem("适应（完整显示）", "contain")
        self.background_mode_combo.addItem("居中（不缩放）", "center")
        layout.addWidget(self._setting_row(
            "显示方式", self.background_mode_combo, 320,
            "决定背景图片如何适配窗口。",
        ))

        self.background_blur_slider = Slider()
        self.background_blur_slider.setRange(0, 20)
        self.background_blur_slider.setValue(DEFAULT_BACKGROUND_BLUR)
        self.background_blur_value = QLabel(
            f"{DEFAULT_BACKGROUND_BLUR} px"
        )
        blur_row = QWidget()
        blur_layout = QHBoxLayout(blur_row)
        blur_layout.setContentsMargins(0, 0, 0, 0)
        blur_layout.addWidget(self.background_blur_slider, 1)
        blur_layout.addWidget(self.background_blur_value)
        layout.addWidget(self._setting_row("模糊", blur_row, 420))

        self.background_dim_slider = Slider()
        self.background_dim_slider.setRange(
            MIN_BACKGROUND_DIM,
            MAX_BACKGROUND_DIM,
        )
        self.background_dim_slider.setValue(DEFAULT_BACKGROUND_DIM)
        self.background_dim_value = QLabel(
            f"{DEFAULT_BACKGROUND_DIM}%"
        )
        dim_row = QWidget()
        dim_layout = QHBoxLayout(dim_row)
        dim_layout.setContentsMargins(0, 0, 0, 0)
        dim_layout.addWidget(self.background_dim_slider, 1)
        dim_layout.addWidget(self.background_dim_value)
        layout.addWidget(self._setting_row("暗化", dim_row, 420))
        self.background_dim_warning = QLabel(
            "背景较亮时文字可能不够清晰"
        )
        self.background_dim_warning.setObjectName("settingsWarning")
        self.background_dim_warning.setWordWrap(True)
        layout.addWidget(self.background_dim_warning)

        layout.addWidget(self._group_title("头像"))
        self.avatar_previews: dict[str, Avatar] = {}
        self.avatar_status_labels: dict[str, QLabel] = {}
        for key, label_text, default_text in (
            ("user_avatar", "我的头像", "默认线性人物图标"),
            ("naiwa_avatar", "奶蛙头像", "默认同标题栏 logo"),
        ):
            preview = Avatar("", 28)
            if key == "user_avatar":
                preview.set_icon("person")
            else:
                preview.set_pixmap(title_logo_pixmap(28))
            self.avatar_previews[key] = preview
            status = QLabel(default_text)
            status.setObjectName("settingsHint")
            status.setWordWrap(True)
            self.avatar_status_labels[key] = status
            holder = QWidget()
            holder_layout = QHBoxLayout(holder)
            holder_layout.setContentsMargins(0, 0, 0, 0)
            holder_layout.setSpacing(10)
            holder_layout.addWidget(preview, 0, Qt.AlignmentFlag.AlignTop)
            text = QVBoxLayout()
            text.setSpacing(6)
            text.addWidget(status)
            row = QHBoxLayout()
            row.setSpacing(6)
            select = AnimatedButton("选择图片")
            select.setObjectName("secondaryButton")
            select.clicked.connect(
                lambda _checked=False, k=key: self.icon_select_requested.emit(k)
            )
            reset = QToolButton()
            reset.setObjectName("secondaryButton")
            reset.setText("恢复默认")
            reset.clicked.connect(
                lambda _checked=False, k=key: (
                    self.reset_personalization_requested.emit(f"icon:{k}")
                )
            )
            row.addWidget(select)
            row.addWidget(reset)
            row.addStretch(1)
            text.addLayout(row)
            holder_layout.addLayout(text, 1)
            layout.addWidget(self._setting_row(label_text, holder, 300))

        layout.addWidget(self._group_title("图标"))
        self.icon_status_labels: dict[str, QLabel] = {}
        self.icon_select_buttons: dict[str, QPushButton] = {}
        for key, label_text in (
            ("app", "应用图标"),
            ("title_logo", "标题栏圆形 logo"),
            ("ball", "悬浮球形象"),
        ):
            status = QLabel("使用默认图标")
            status.setObjectName("settingsHint")
            status.setWordWrap(True)
            self.icon_status_labels[key] = status
            holder = QWidget()
            holder_layout = QVBoxLayout(holder)
            holder_layout.setContentsMargins(0, 0, 0, 0)
            holder_layout.setSpacing(6)
            holder_layout.addWidget(status)
            row = QHBoxLayout()
            row.setSpacing(6)
            select_button = AnimatedButton("选择图片")
            select_button.setObjectName("secondaryButton")
            select_button.clicked.connect(
                lambda _checked=False, key=key: (
                    self.icon_select_requested.emit(key)
                )
            )
            reset_button = QToolButton()
            reset_button.setObjectName("secondaryButton")
            reset_button.setText("恢复默认")
            reset_button.clicked.connect(
                lambda _checked=False, key=key: (
                    self.reset_personalization_requested.emit(
                        f"icon:{key}"
                    )
                )
            )
            row.addWidget(select_button)
            row.addWidget(reset_button)
            row.addStretch(1)
            holder_layout.addLayout(row)
            self.icon_select_buttons[key] = select_button
            layout.addWidget(self._setting_row(label_text, holder, 300))

        self.all_icons_button = AnimatedButton("全部使用同一张图")
        self.all_icons_button.setObjectName("secondaryButton")
        self.all_icons_button.clicked.connect(
            self.backgrounds_icons_same_requested.emit
        )
        layout.addWidget(self.all_icons_button, 0, Qt.AlignmentFlag.AlignLeft)

        layout.addWidget(self._group_title("桌面快捷方式"))
        self.shortcut_hint_label = QLabel(
            "快捷方式直接调用 Windows IShellLink；不会通过 PowerShell、"
            "VBS 或 cmd 拼接命令。桌面可能由 Parallels 共享到 Mac。"
            "移动程序文件夹后需重新创建。"
        )
        self.shortcut_hint_label.setObjectName("settingsHint")
        self.shortcut_hint_label.setWordWrap(True)
        layout.addWidget(self.shortcut_hint_label)
        self.shortcut_status_label = QLabel()
        self.shortcut_status_label.setObjectName("settingsHint")
        self.shortcut_status_label.setWordWrap(True)
        layout.addWidget(self.shortcut_status_label)
        shortcut_buttons = QHBoxLayout()
        shortcut_buttons.setSpacing(8)
        self.create_shortcut_button = AnimatedButton(
            "创建/更新桌面快捷方式"
        )
        self.create_shortcut_button.setObjectName("sendButton")
        self.create_shortcut_button.clicked.connect(
            self.create_shortcut_requested.emit
        )
        self.delete_shortcut_button = QToolButton()
        self.delete_shortcut_button.setObjectName("secondaryButton")
        self.delete_shortcut_button.setText("删除本软件快捷方式")
        self.delete_shortcut_button.clicked.connect(
            self.delete_shortcut_requested.emit
        )
        shortcut_buttons.addWidget(self.create_shortcut_button)
        shortcut_buttons.addWidget(self.delete_shortcut_button)
        shortcut_buttons.addStretch(1)
        shortcut_holder = QWidget()
        shortcut_holder.setLayout(shortcut_buttons)
        layout.addWidget(shortcut_holder)

        self.reset_all_personalization_button = AnimatedButton(
            "全部恢复默认"
        )
        self.reset_all_personalization_button.setObjectName(
            "secondaryButton"
        )
        self.reset_all_personalization_button.clicked.connect(
            lambda: self.reset_personalization_requested.emit("all")
        )
        layout.addWidget(self.reset_all_personalization_button, 0, Qt.AlignmentFlag.AlignLeft)

        self.interface_name_edit.editingFinished.connect(
            self._emit_personalization_preview
        )
        self.software_name_edit.editingFinished.connect(
            self._emit_personalization_preview
        )
        self.background_mode_combo.currentIndexChanged.connect(
            self._emit_personalization_preview
        )
        self.background_blur_slider.valueChanged.connect(
            self._background_controls_changed
        )
        self.background_dim_slider.valueChanged.connect(
            self._background_controls_changed
        )
        layout.addStretch()
        return scroll

    def _build_pet_page(self) -> QScrollArea:
        scroll, layout = self._new_page(PAGE_PET)
        layout.addWidget(self._group_title("连接状态"))
        self.pet_hint = QLabel("正在连接桌宠…")
        self.pet_hint.setObjectName("settingsHint")
        self.pet_hint.setWordWrap(True)
        layout.addWidget(self.pet_hint)
        self.pet_retry_button = AnimatedButton("重新连接")
        self.pet_retry_button.setObjectName("secondaryButton")
        self.pet_retry_button.clicked.connect(self.refresh_pet_page)
        layout.addWidget(self.pet_retry_button, 0, Qt.AlignmentFlag.AlignLeft)

        layout.addWidget(self._group_title("桌宠设置"))
        self.pet_form = QWidget()
        self.pet_form.setObjectName("petForm")
        form = QVBoxLayout(self.pet_form)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(0)
        first_row = True

        def add_row(row: QWidget) -> None:
            nonlocal first_row
            if not first_row:
                line = QFrame()
                line.setObjectName("settingsRowDivider")
                line.setFixedHeight(1)
                form.addWidget(line)
            form.addWidget(row)
            first_row = False

        self.pet_scale_slider = Slider()
        self.pet_scale_slider.setRange(50, 150)
        self.pet_scale_slider.setValue(100)
        self.pet_scale_value = QLabel("100")
        self.pet_scale_value.setMinimumWidth(44)
        self.pet_scale_slider.valueChanged.connect(
            lambda value: self.pet_scale_value.setText(str(value))
        )
        scale_row = QWidget()
        scale_layout = QHBoxLayout(scale_row)
        scale_layout.setContentsMargins(0, 0, 0, 0)
        scale_layout.addWidget(self.pet_scale_slider, 1)
        scale_layout.addWidget(self.pet_scale_value)
        add_row(self._setting_row("大小", scale_row, 420))

        self.pet_sound_checkbox = SwitchRow("启用声音")
        add_row(self.pet_sound_checkbox)

        self.pet_volume_slider = Slider()
        self.pet_volume_slider.setRange(0, 100)
        self.pet_volume_slider.setValue(70)
        self.pet_volume_value = QLabel("70")
        self.pet_volume_value.setMinimumWidth(44)
        self.pet_volume_slider.valueChanged.connect(
            lambda value: self.pet_volume_value.setText(f"{value}%")
        )
        volume_row = QWidget()
        volume_layout = QHBoxLayout(volume_row)
        volume_layout.setContentsMargins(0, 0, 0, 0)
        volume_layout.addWidget(self.pet_volume_slider, 1)
        volume_layout.addWidget(self.pet_volume_value)
        add_row(self._setting_row("音量", volume_row, 420))

        self.pet_mute_checkbox = SwitchRow("静音")
        self.pet_mute_checkbox.toggled.connect(self._pet_mute_changed)
        add_row(self.pet_mute_checkbox)

        self.pet_autorun_checkbox = SwitchRow("开机自启（主程序）")
        add_row(self.pet_autorun_checkbox)

        self.pet_autohide_checkbox = SwitchRow("全屏时自动隐藏")
        add_row(self.pet_autohide_checkbox)

        self.pet_click_combo = AnimatedComboBox()
        self.pet_click_combo.addItems(["打开对话", "无"])
        add_row(self._setting_row("单击行为", self.pet_click_combo))

        self.pet_double_checkbox = SwitchRow("双击触发表情动作")
        add_row(self.pet_double_checkbox)

        self.pet_delay_slider = Slider()
        self.pet_delay_slider.setRange(250, 600)
        self.pet_delay_slider.setValue(350)
        self.pet_delay_value = QLabel("350 ms")
        self.pet_delay_value.setMinimumWidth(60)
        self.pet_delay_slider.valueChanged.connect(
            lambda value: self.pet_delay_value.setText(f"{value} ms")
        )
        delay_row = QWidget()
        delay_layout = QHBoxLayout(delay_row)
        delay_layout.setContentsMargins(0, 0, 0, 0)
        delay_layout.addWidget(self.pet_delay_slider, 1)
        delay_layout.addWidget(self.pet_delay_value)
        add_row(self._setting_row("单击延迟", delay_row, 420))

        self._pet_controls = [
            self.pet_scale_slider, self.pet_sound_checkbox,
            self.pet_volume_slider, self.pet_mute_checkbox,
            self.pet_autorun_checkbox, self.pet_autohide_checkbox,
            self.pet_click_combo, self.pet_double_checkbox,
            self.pet_delay_slider,
        ]
        self._pet_service = PetSettingsService()
        self._pet_volume_back = 70
        self.pet_form.setEnabled(False)
        layout.addWidget(self.pet_form)
        layout.addStretch()
        return scroll

    def _pet_mute_changed(self, muted: bool) -> None:
        if muted:
            if self.pet_volume_slider.value() > 0:
                self._pet_volume_back = self.pet_volume_slider.value()
            self.pet_volume_slider.setValue(0)
            self.pet_volume_slider.setEnabled(False)
        else:
            self.pet_volume_slider.setEnabled(True)
            self.pet_volume_slider.setValue(max(1, self._pet_volume_back))

    def bind_pet_bridge(self, bridge) -> None:
        self._pet_service.close()
        self._pet_service = PetSettingsService(bridge=bridge)

    def refresh_pet_page(self) -> None:
        data = self._pet_service.connect()
        if not data:
            self.pet_hint.setText(
                "桌宠未连接。请先以桥接模式启动桌宠（--bridge）；"
                "连接后点击“重新连接”。"
            )
            self.pet_form.setEnabled(False)
            self.pet_retry_button.setEnabled(True)
            self.pet_autorun_checkbox.setChecked(main_startup_enabled())
            return
        self.pet_hint.setText("已连接桌宠。修改后点击“保存”写入桌宠。")
        self.pet_form.setEnabled(True)
        self.pet_retry_button.setEnabled(True)
        scale = int(data.get("scale", 100))
        volume = int(data.get("volume", 70))
        self.pet_scale_slider.setValue(max(50, min(150, scale)))
        self.pet_sound_checkbox.setChecked(bool(data.get("sound", True)))
        self.pet_volume_slider.setValue(max(0, min(100, volume)))
        self._pet_volume_back = volume if volume > 0 else 70
        self.pet_mute_checkbox.blockSignals(True)
        self.pet_mute_checkbox.setChecked(volume == 0)
        self.pet_mute_checkbox.blockSignals(False)
        self.pet_volume_slider.setEnabled(volume > 0)
        self.pet_autohide_checkbox.setChecked(bool(data.get("autohide", True)))
        self.pet_click_combo.setCurrentIndex(
            0 if bool(data.get("click_chat", True)) else 1
        )
        self.pet_double_checkbox.setChecked(
            bool(data.get("double_click_actions", True))
        )
        self.pet_delay_slider.setValue(
            max(250, min(600, int(data.get("click_delay_ms", 350))))
        )
        self.pet_autorun_checkbox.setChecked(main_startup_enabled())

    def pet_values(self) -> dict[str, object]:
        return {
            "scale": self.pet_scale_slider.value(),
            "sound": self.pet_sound_checkbox.isChecked(),
            "volume": 0 if self.pet_mute_checkbox.isChecked()
            else self.pet_volume_slider.value(),
            "autohide": self.pet_autohide_checkbox.isChecked(),
            "click_chat": self.pet_click_combo.currentIndex() == 0,
            "double_click_actions": self.pet_double_checkbox.isChecked(),
            "click_delay_ms": self.pet_delay_slider.value(),
        }

    def apply_pet_settings(self) -> None:
        if not self._pet_service.connected:
            return
        applied = self._pet_service.apply(self.pet_values())
        set_main_startup(self.pet_autorun_checkbox.isChecked())
        if applied is None:
            self.pet_hint.setText("写入桌宠失败；请检查桥接连接。")
            self.pet_form.setEnabled(False)
        else:
            self.pet_hint.setText("桌宠设置已保存。")

    def _build_persona_page(self) -> QScrollArea:
        scroll, layout = self._new_page(PAGE_PERSONA)
        layout.addWidget(self._group_title("回答语气"))
        self.persona_strength = Segmented(list(PERSONA_STRENGTHS.values()))
        layout.addWidget(self._setting_row("人设强度", self.persona_strength, 420))

        self.persona_style = AnimatedComboBox()
        for key, (label, _prompt) in PERSONA_PRESETS.items():
            self.persona_style.addItem(label, key)
        layout.addWidget(self._setting_row("回答风格", self.persona_style))

        self.persona_prompt = QPlainTextEdit()
        self.persona_prompt.setObjectName("personaPromptEdit")
        self.persona_prompt.setAccessibleName("自定义语气")
        self.persona_prompt.setFixedHeight(116)
        self.persona_prompt.setTabChangesFocus(True)
        self.persona_prompt.setPlaceholderText(
            f"选填，最多 {PERSONA_MAX_PROMPT} 字。例如：少用感叹号，说明如何复核。"
        )
        layout.addWidget(self._setting_row("自定义语气", self.persona_prompt, 480))

        reset = AnimatedButton("恢复默认")
        reset.setObjectName("personaResetButton")
        reset.set_role("secondary")
        reset.clicked.connect(lambda: self.set_persona_values(PersonaConfig()))
        layout.addWidget(self._setting_row("", reset, 110))
        self.set_persona_values(PersonaConfig())
        layout.addWidget(self._group_title("快速对话"))
        self.quick_prompt_mode = AnimatedComboBox()
        self.quick_prompt_mode.addItem("通用助手", "assistant")
        self.quick_prompt_mode.addItem("跟随当前模式", "follow")
        layout.addWidget(self._setting_row("回答方式", self.quick_prompt_mode))
        layout.addStretch()
        return scroll

    def set_persona_values(self, persona: PersonaConfig) -> None:
        strengths = tuple(PERSONA_STRENGTHS)
        self.persona_strength._group.button(strengths.index(persona.strength)).setChecked(True)
        self._set_combo_data(self.persona_style, persona.style)
        self.persona_prompt.setPlainText(persona.prompt)

    def show_persona_page(self) -> None:
        self.tabs.setCurrentIndex(PAGE_PERSONA)

    def _new_page(self, index: int) -> tuple[QScrollArea, QVBoxLayout]:
        scroll = SmoothScrollArea()
        scroll.setObjectName("settingsScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        scroll.setVerticalScrollBar(RoundedScrollBar(Qt.Orientation.Vertical, scroll))
        scroll.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Ignored,
        )
        scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        content = QWidget()
        content.setObjectName("settingsContent")
        outer = QHBoxLayout(content)
        outer.setContentsMargins(SPACE["page"], SPACE["xl"],
                                 SPACE["page"], SPACE["page"])
        outer.setSpacing(0)
        column = QWidget()
        column.setFixedWidth(LAYOUT["contentMaxWidth"])
        column.setSizePolicy(QSizePolicy.Policy.Fixed,
                             QSizePolicy.Policy.Preferred)
        col = QVBoxLayout(column)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(SPACE["gap"])
        title = QLabel(PAGE_TITLES[index])
        title.setObjectName("pageTitle")
        subtitle = QLabel(PAGE_DESCRIPTIONS[index])
        subtitle.setObjectName("pageSubtitle")
        subtitle.setWordWrap(True)
        col.addWidget(title)
        col.addWidget(subtitle)
        body = SettingsBodyLayout()
        col.addLayout(body)
        outer.addStretch(1)
        outer.addWidget(column, 0)
        outer.addStretch(1)
        scroll.setWidget(content)
        self.scroll_areas[index] = scroll
        self._page_columns[index] = column
        return scroll, body

    def _group_title(self, text: str) -> QWidget:
        return _GroupTitle(text)

    def _setting_row(
        self,
        label_text: str,
        field: QWidget,
        width: int = 320,
        description: str = "",
    ) -> QWidget:
        row = QWidget()
        row.setMinimumHeight(LAYOUT["settingRowMinHeight"])
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        text = QVBoxLayout()
        text.setContentsMargins(0, 0, 0, 0)
        text.setSpacing(2)
        label = QLabel(label_text)
        label.setObjectName("rowTitle")
        self._scrim_labels.append(label)
        text.addWidget(label)
        if description:
            hint = QLabel(description)
            hint.setObjectName("rowDescription")
            hint.setWordWrap(True)
            text.addWidget(hint)
        layout.addLayout(text, 1)
        field.setFixedWidth(width)
        layout.addWidget(field, 0, Qt.AlignmentFlag.AlignRight)
        return row

    def set_values(self, config: AppConfig, api_key: str | None) -> None:
        self._loading_settings = True
        try:
            self._set_values(config, api_key)
        finally:
            self._loading_settings = False

    def _set_values(self, config: AppConfig, api_key: str | None) -> None:
        self.set_persona_values(config.persona)
        self._set_combo_data(
            self.quick_prompt_mode, "follow" if config.quick_follow_work_mode else "assistant",
        )
        self.api_key_edit.setText(api_key or "")
        self.api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_edit.deselect()
        self.api_key_edit.setCursorPosition(len(api_key or ""))
        self.key_toggle_button.setText("显示")
        self.access_selection.set_selected(config.access_method)
        self._official_login_consent_version = (
            config.official_login_consent_version
        )
        self._official_login_terms_read_date = (
            config.official_login_terms_read_date
        )
        self._official_login_consent_at = config.official_login_consent_at
        self._official_consent_current = (
            self._official_login_consent_version
            == OFFICIAL_LOGIN_RISK_VERSION
            and self._official_login_terms_read_date
            == OFFICIAL_LOGIN_TERMS_READ_DATE
            and bool(self._official_login_consent_at)
        )
        self._browser_mode_consent_version = (
            config.browser_mode_consent_version
        )
        self._browser_mode_terms_read_date = (
            config.browser_mode_terms_read_date
        )
        self._browser_mode_consent_at = config.browser_mode_consent_at
        self._browser_consent_current = (
            self._browser_mode_consent_version
            == BROWSER_MODE_RISK_VERSION
            and self._browser_mode_terms_read_date
            == BROWSER_MODE_TERMS_READ_DATE
            and bool(self._browser_mode_consent_at)
        )
        self._browser_clipboard_auto_clear_enabled = (
            config.browser_clipboard_auto_clear_enabled
        )
        self._browser_clipboard_clear_seconds = (
            config.browser_clipboard_clear_seconds
        )
        self._browser_screen_capture_consent_version = (
            config.browser_screen_capture_consent_version
        )
        self._browser_voice_consent_version = (
            config.browser_voice_consent_version
        )
        self.work_mode_selection.set_selected(config.work_mode)
        self.base_url_edit.setText(config.base_url)
        self.model_edit.setText(config.model)
        self.timeout_spin.setValue(config.timeout_seconds)
        for definition in HOTKEY_DEFINITIONS:
            self.hotkey_editors[definition.key].set_value(
                config.hotkeys.get(definition.key, definition.default)
            )
        self.image_max_edge_spin.setValue(config.image_max_edge)
        opacity_percent = round(config.opacity * 100)
        self.opacity_slider.setValue(opacity_percent)
        self.opacity_value_label.setText(f"{opacity_percent}%")
        self.auto_send_checkbox.setChecked(config.auto_send_screenshot)
        self.no_focus_checkbox.setChecked(config.no_focus_mode)
        self.assistant_ball_persistent_checkbox.setChecked(
            config.assistant_ball_persistent
        )
        self.assistant_auto_hide_spin.setValue(
            config.assistant_auto_hide_seconds
        )
        with QSignalBlocker(self.assistant_ball_size_slider):
            self.assistant_ball_size_slider.setValue(
                config.assistant_ball_size
            )
        self.assistant_ball_size_value_label.setText(
            f"{config.assistant_ball_size} px"
        )
        self.screen_auto_send_checkbox.setChecked(
            config.screen_recognition_auto_send
        )
        self.screen_image_max_edge_spin.setValue(
            config.screen_recognition_image_max_edge
        )
        self.screen_prompt_edit.setPlainText(
            config.screen_recognition_prompt
        )
        self.set_screen_consent_state(
            config.screen_recognition_consent_version >= 1
        )
        with QSignalBlocker(self.voice_enabled_checkbox):
            self.voice_enabled_checkbox.setChecked(config.voice_enabled)
        self.voice_auto_listen_checkbox.setChecked(
            config.voice_auto_listen
        )
        self.voice_auto_send_checkbox.setChecked(config.voice_auto_send)
        self.voice_start_tone_checkbox.setChecked(
            config.voice_start_tone_enabled
        )
        self._set_combo_data(
            self.voice_language_combo,
            config.voice_language,
        )
        self._set_combo_data(
            self.microphone_combo,
            config.voice_microphone_device,
        )
        self.voice_silence_spin.setValue(config.voice_silence_seconds)
        self.voice_max_record_spin.setValue(
            config.voice_max_record_seconds
        )
        self.set_voice_consent_state(config.voice_consent_version >= 1)
        self.set_browser_screen_consent_state(
            config.browser_screen_capture_consent_version >= 1
        )
        self.set_browser_voice_consent_state(
            config.browser_voice_consent_version >= 1
        )
        self.browser_clipboard_auto_clear_checkbox.setChecked(
            config.browser_clipboard_auto_clear_enabled
        )
        self.browser_clipboard_seconds_spin.setValue(
            config.browser_clipboard_clear_seconds
        )
        self._update_browser_clipboard_controls(
            config.browser_clipboard_auto_clear_enabled
        )
        self._update_voice_controls(
            self.voice_enabled_checkbox.isChecked()
        )
        self.set_personalization_values(config.personalization)
        self._acrylic_desired_enabled = config.acrylic_enabled
        with QSignalBlocker(self.acrylic_checkbox):
            self.acrylic_checkbox.setChecked(config.acrylic_enabled)
            theme_index = {"light": 0, "dark": 1, "system": 2}.get(
                getattr(config, "theme", "system"), 2
            )
            self.theme_segmented._group.button(theme_index).setChecked(True)
            motion_index = {"system": 0, "on": 1, "off": 2}.get(
                getattr(config, "motion_mode", "system"), 0
            )
            self.motion_segmented._group.button(motion_index).setChecked(True)
            emphasis_index = {"轻": 0, "更轻": 1, "极淡": 2}.get(
                getattr(config, "control_emphasis", "更轻"), 1
            )
            self.emphasis_segmented._group.button(emphasis_index).setChecked(True)
            self.attachment_token_spin.setValue(
                getattr(config, "attachment_token_budget", 48000))
        self.acrylic_checkbox.setEnabled(True)
        self.acrylic_status_label.clear()
        self.acrylic_status_label.hide()
        self.clear_status()
        for scroll in self.scroll_areas.values():
            scroll.verticalScrollBar().setValue(0)
        self.tabs.setCurrentIndex(PAGE_ACCESS)
        self._update_assistant_controls()
        self._update_official_controls()
        self._update_browser_controls()
        self._validate_hotkey_editors()

    def appearance_values(self) -> tuple[str, str, str]:
        theme = ("light", "dark", "system")[
            max(0, min(2, self.theme_segmented.current()))
        ]
        emphasis = ("轻", "更轻", "极淡")[
            max(0, min(2, self.emphasis_segmented.current()))
        ]
        motion = ("system", "on", "off")[
            max(0, min(2, self.motion_segmented.current()))
        ]
        return theme, emphasis, motion

    def values(self) -> SettingsValues:
        theme, emphasis, motion = self.appearance_values()
        return SettingsValues(
            api_key=self.api_key_edit.text().strip(),
            access_method=(
                self.access_selection.selected_key()
                or DEFAULT_ACCESS_METHOD
            ),
            work_mode=(
                self.work_mode_selection.selected_key()
                or DEFAULT_WORK_MODE
            ),
            base_url=self.base_url_edit.text().strip(),
            model=self.model_edit.text().strip(),
            timeout_seconds=self.timeout_spin.value(),
            hotkeys={
                key: editor.value()
                for key, editor in self.hotkey_editors.items()
            },
            image_max_edge=self.image_max_edge_spin.value(),
            auto_send_screenshot=self.auto_send_checkbox.isChecked(),
            no_focus_mode=self.no_focus_checkbox.isChecked(),
            opacity=self.opacity_slider.value() / 100,
            acrylic_enabled=self._acrylic_desired_enabled,
            theme=theme,
            motion_mode=motion,
            control_emphasis=emphasis,
            attachment_token_budget=self.attachment_token_spin.value(),
            assistant_ball_persistent=(
                self.assistant_ball_persistent_checkbox.isChecked()
            ),
            assistant_auto_hide_seconds=self.assistant_auto_hide_spin.value(),
            assistant_ball_size=self.assistant_ball_size_slider.value(),
            screen_recognition_auto_send=(
                self.screen_auto_send_checkbox.isChecked()
            ),
            screen_recognition_prompt=(
                self.screen_prompt_edit.toPlainText().strip()
            ),
            screen_recognition_image_max_edge=(
                self.screen_image_max_edge_spin.value()
            ),
            screen_recognition_consent_version=(
                1 if self._screen_consent_granted else 0
            ),
            voice_enabled=self.voice_enabled_checkbox.isChecked(),
            voice_auto_listen=self.voice_auto_listen_checkbox.isChecked(),
            voice_auto_send=self.voice_auto_send_checkbox.isChecked(),
            voice_language=str(
                self.voice_language_combo.currentData()
                or DEFAULT_VOICE_LANGUAGE
            ),
            voice_microphone_device=str(
                self.microphone_combo.currentData() or ""
            ),
            voice_silence_seconds=round(
                self.voice_silence_spin.value(),
                1,
            ),
            voice_max_record_seconds=(
                self.voice_max_record_spin.value()
            ),
            voice_start_tone_enabled=(
                self.voice_start_tone_checkbox.isChecked()
            ),
            voice_consent_version=(
                1 if self._voice_consent_granted else 0
            ),
            official_login_consent_version=(
                self._official_login_consent_version
            ),
            official_login_terms_read_date=(
                self._official_login_terms_read_date
            ),
            official_login_consent_at=self._official_login_consent_at,
            browser_mode_consent_version=(
                self._browser_mode_consent_version
            ),
            browser_mode_terms_read_date=(
                self._browser_mode_terms_read_date
            ),
            browser_mode_consent_at=self._browser_mode_consent_at,
            browser_clipboard_auto_clear_enabled=(
                self.browser_clipboard_auto_clear_checkbox.isChecked()
            ),
            browser_clipboard_clear_seconds=(
                self.browser_clipboard_seconds_spin.value()
            ),
            browser_screen_capture_consent_version=(
                self._browser_screen_capture_consent_version
            ),
            browser_voice_consent_version=(
                self._browser_voice_consent_version
            ),
            persona=PersonaConfig(
                tuple(PERSONA_STRENGTHS)[self.persona_strength.current()],
                self.persona_style.currentData(),
                self.persona_prompt.toPlainText().strip(),
            ),
            quick_follow_work_mode=self.quick_prompt_mode.currentData() == "follow",
            personalization=self.personalization_values(),
        )

    def set_personalization_values(
        self,
        personalization: PersonalizationConfig,
    ) -> None:
        self._loading_personalization = True
        try:
            self.interface_name_edit.setText(
                personalization.interface_name
            )
            self.software_name_edit.setText(
                personalization.software_name
            )
            self._set_combo_data(
                self.background_mode_combo,
                personalization.background_mode,
            )
            self.background_blur_slider.setValue(
                personalization.background_blur
            )
            self.background_dim_slider.setValue(
                personalization.background_dim
            )
            self._background_asset_id = (
                personalization.background_asset
            )
            self._app_icon_asset_id = (
                personalization.app_icon_asset
            )
            self._title_logo_asset_id = (
                personalization.title_logo_asset
            )
            self._title_logo_preview_path = str(
                resolve_committed_asset(self._title_logo_asset_id) or ""
            )
            self._ball_image_asset_id = (
                personalization.ball_image_asset
            )
            self._user_avatar_asset_id = personalization.user_avatar_asset
            self._naiwa_avatar_asset_id = personalization.naiwa_avatar_asset
            self._user_avatar_preview_path = str(
                resolve_committed_asset(self._user_avatar_asset_id) or ""
            )
            self._naiwa_avatar_preview_path = str(
                resolve_committed_asset(self._naiwa_avatar_asset_id) or ""
            )
            self._update_asset_statuses()
        finally:
            self._loading_personalization = False

    def personalization_values(self) -> PersonalizationConfig:
        return PersonalizationConfig(
            interface_name=self.interface_name_edit.text().strip(),
            software_name=self.software_name_edit.text().strip(),
            background_asset=self._background_asset_id,
            background_mode=str(
                self.background_mode_combo.currentData()
                or DEFAULT_BACKGROUND_MODE
            ),
            background_blur=self.background_blur_slider.value(),
            background_dim=self.background_dim_slider.value(),
            app_icon_asset=self._app_icon_asset_id,
            title_logo_asset=self._title_logo_asset_id,
            ball_image_asset=self._ball_image_asset_id,
            user_avatar_asset=self._user_avatar_asset_id,
            naiwa_avatar_asset=self._naiwa_avatar_asset_id,
        )

    def set_asset_selected(
        self,
        kind: str,
        asset_id: str,
        preview_path: str = "",
    ) -> None:
        if kind == "background":
            self._background_asset_id = asset_id
        elif kind == "app":
            self._app_icon_asset_id = asset_id
        elif kind == "title_logo":
            self._title_logo_asset_id = asset_id
            self._title_logo_preview_path = preview_path
        elif kind == "ball":
            self._ball_image_asset_id = asset_id
        elif kind == "user_avatar":
            self._user_avatar_asset_id = asset_id
            self._user_avatar_preview_path = preview_path
        elif kind == "naiwa_avatar":
            self._naiwa_avatar_asset_id = asset_id
            self._naiwa_avatar_preview_path = preview_path
        self._update_asset_statuses()
        self._emit_personalization_preview()

    def clear_asset(self, kind: str) -> None:
        if kind == "background":
            self._background_asset_id = ""
        elif kind == "app":
            self._app_icon_asset_id = ""
        elif kind == "title_logo":
            self._title_logo_asset_id = ""
            self._title_logo_preview_path = ""
        elif kind == "ball":
            self._ball_image_asset_id = ""
        elif kind == "user_avatar":
            self._user_avatar_asset_id = ""
            self._user_avatar_preview_path = ""
        elif kind == "naiwa_avatar":
            self._naiwa_avatar_asset_id = ""
            self._naiwa_avatar_preview_path = ""
        self._update_asset_statuses()
        self._emit_personalization_preview()

    def set_shortcut_status(
        self,
        message: str,
        *,
        is_error: bool = False,
    ) -> None:
        self.shortcut_status_label.setText(message)
        self.shortcut_status_label.setProperty("error", is_error)
        self.shortcut_status_label.style().unpolish(
            self.shortcut_status_label
        )
        self.shortcut_status_label.style().polish(
            self.shortcut_status_label
        )

    def _update_asset_statuses(self) -> None:
        self.background_status_label.setText(
            "已选择自定义背景"
            if self._background_asset_id
            else "使用主题默认背景"
        )
        states = {
            "app": bool(self._app_icon_asset_id),
            "title_logo": bool(self._title_logo_asset_id),
            "ball": bool(self._ball_image_asset_id),
        }
        for key, selected in states.items():
            self.icon_status_labels[key].setText(
                "已选择自定义图片" if selected else "使用默认图标"
            )
        avatar_states = {
            "user_avatar": bool(self._user_avatar_asset_id),
            "naiwa_avatar": bool(self._naiwa_avatar_asset_id),
        }
        for key, selected in avatar_states.items():
            self.avatar_status_labels[key].setText(
                "已选择自定义图片"
                if selected
                else ("默认线性人物图标" if key == "user_avatar"
                      else "默认同标题栏 logo")
            )
        self._update_avatar_previews()
        self._background_controls_changed()

    def _update_avatar_previews(self) -> None:
        user = self.avatar_previews["user_avatar"]
        naiwa = self.avatar_previews["naiwa_avatar"]
        user_pixmap = (
            QPixmap(self._user_avatar_preview_path)
            if self._user_avatar_preview_path
            else QPixmap()
        )
        if not user_pixmap.isNull():
            user.set_pixmap(user_pixmap)
            user.set_icon("")
        else:
            user.set_pixmap(None)
            user.set_icon("person")
        title_pixmap = (
            QPixmap(self._title_logo_preview_path)
            if self._title_logo_preview_path
            else QPixmap()
        )
        if title_pixmap.isNull():
            title_pixmap = title_logo_pixmap(28)
        naiwa_pixmap = (
            QPixmap(self._naiwa_avatar_preview_path)
            if self._naiwa_avatar_preview_path
            else QPixmap()
        )
        naiwa.set_pixmap(
            naiwa_pixmap if not naiwa_pixmap.isNull() else title_pixmap
        )

    def _background_controls_changed(self, _value: int = 0) -> None:
        blur = self.background_blur_slider.value()
        dim = self.background_dim_slider.value()
        self.background_blur_value.setText(f"{blur} px")
        self.background_dim_value.setText(f"{dim}%")
        self.background_dim_warning.setVisible(dim < 35)
        self._emit_personalization_preview()

    def _emit_personalization_preview(self) -> None:
        if self._loading_personalization:
            return
        self.personalization_preview.emit(
            self.personalization_values()
        )

    def set_acrylic_availability(self, available: bool, reason: str) -> None:
        self.acrylic_checkbox.setEnabled(available)
        with QSignalBlocker(self.acrylic_checkbox):
            self.acrylic_checkbox.setChecked(
                self._acrylic_desired_enabled if available else False
            )
        if available:
            self.acrylic_status_label.clear()
            self.acrylic_status_label.hide()
        else:
            self.acrylic_status_label.setText(reason)
            self.acrylic_status_label.show()

    def set_readability_opacity(self, opacity: float) -> None:
        alpha = readability_scrim_alpha(opacity)
        style = (
            "background-color: transparent;"
            if alpha == 0
            else f"background-color: rgba(6, 9, 18, {alpha});"
        )
        for label in self._scrim_labels:
            label.setStyleSheet(style)

    def _remember_acrylic_preference(self, checked: bool) -> None:
        self._acrylic_desired_enabled = checked

    def _update_assistant_controls(self) -> None:
        enabled = (
            self.work_mode_selection.selected_key()
            == "global_assistant"
        )
        self.assistant_ball_persistent_checkbox.setEnabled(enabled)
        self.assistant_auto_hide_spin.setEnabled(enabled)
        self.assistant_ball_size_slider.setEnabled(enabled)
        self.assistant_ball_size_reset_button.setEnabled(enabled)

    def _access_selection_changed(self, key: str) -> None:
        if self._loading_settings:
            return
        self._update_official_controls()
        self.access_method_requested.emit(key)

    def set_official_web_state(
        self,
        *,
        installed: bool,
        message: str,
        consent_current: bool,
        consent_version: int | None = None,
        terms_read_date: str | None = None,
        consent_at: str | None = None,
    ) -> None:
        self._official_component_installed = bool(installed)
        self._official_consent_current = bool(consent_current)
        if consent_version is not None:
            self._official_login_consent_version = consent_version
        if terms_read_date is not None:
            self._official_login_terms_read_date = terms_read_date
        if consent_at is not None:
            self._official_login_consent_at = consent_at
        self.official_component_status_label.setText(message)
        self._update_official_controls()

    def select_access_method(self, key: str) -> None:
        self._loading_settings = True
        try:
            self.access_selection.set_selected(key)
        finally:
            self._loading_settings = False

    def set_official_consent(
        self,
        *,
        version: int,
        terms_read_date: str,
        consent_at: str,
    ) -> None:
        self._official_login_consent_version = version
        self._official_login_terms_read_date = terms_read_date
        self._official_login_consent_at = consent_at
        self._official_consent_current = (
            version == OFFICIAL_LOGIN_RISK_VERSION
            and terms_read_date == OFFICIAL_LOGIN_TERMS_READ_DATE
            and bool(consent_at)
        )
        self._update_official_controls()

    def clear_official_consent(self) -> None:
        self._official_login_consent_version = 0
        self._official_login_terms_read_date = ""
        self._official_login_consent_at = ""
        self._official_consent_current = False
        self._update_official_controls()

    def set_browser_mode_state(
        self,
        *,
        installed: bool,
        message: str,
        consent_current: bool,
        consent_version: int | None = None,
        terms_read_date: str | None = None,
        consent_at: str | None = None,
    ) -> None:
        self._official_component_installed = bool(installed)
        self._browser_consent_current = bool(consent_current)
        if consent_version is not None:
            self._browser_mode_consent_version = consent_version
        if terms_read_date is not None:
            self._browser_mode_terms_read_date = terms_read_date
        if consent_at is not None:
            self._browser_mode_consent_at = consent_at
        self.browser_status_label.setText(message)
        self._update_browser_controls()
        self._update_official_controls()

    def set_browser_consent(
        self,
        *,
        version: int,
        terms_read_date: str,
        consent_at: str,
    ) -> None:
        self._browser_mode_consent_version = version
        self._browser_mode_terms_read_date = terms_read_date
        self._browser_mode_consent_at = consent_at
        self._browser_consent_current = (
            version == BROWSER_MODE_RISK_VERSION
            and terms_read_date == BROWSER_MODE_TERMS_READ_DATE
            and bool(consent_at)
        )
        self._update_browser_controls()

    def clear_browser_consent(self) -> None:
        self._browser_mode_consent_version = 0
        self._browser_mode_terms_read_date = ""
        self._browser_mode_consent_at = ""
        self._browser_consent_current = False
        self._update_browser_controls()

    def set_browser_chromium_version(self, version: str) -> None:
        self._browser_chromium_version = version.strip()
        self.browser_chromium_label.setText(
            (
                f"内嵌 Chromium 版本：{self._browser_chromium_version}"
                if self._browser_chromium_version
                else "内嵌 Chromium 版本：启动浏览器后显示"
            )
        )

    def _update_official_controls(self) -> None:
        if hasattr(self, "access_selection"):
            self.access_selection.set_option_enabled(
                "official_login", False, "已停用",
                "请选择 DeepSeek 官网（浏览器模式）。",
            )
            self.access_selection.set_option_enabled(
                "official_browser",
                self._official_component_installed,
                (
                    "独立浏览器 · 不读取页面"
                    if self._official_component_installed
                    else "需先导入实验性组件"
                ),
                "请先导入由本机构建并通过校验的官网组件。",
            )
        if hasattr(self, "official_login_button"):
            self.official_login_button.setEnabled(False)
            self.official_login_button.hide()
            self.official_risk_button.hide()
            self.official_revoke_button.setEnabled(self._official_consent_current)
            self.official_revoke_button.setVisible(self._official_consent_current)

    def _update_browser_controls(self) -> None:
        if not hasattr(self, "browser_open_button"):
            return
        ready = (
            self._official_component_installed
            and self._browser_consent_current
        )
        self.browser_open_button.setEnabled(ready)
        self.browser_revoke_button.setEnabled(
            self._browser_consent_current
        )
        self.browser_open_button.setToolTip(
            ""
            if ready
            else (
                "请先选择该接入方式并完成浏览器模式风险确认。"
                if self._official_component_installed
                else "请先导入由本机构建并通过校验的官网组件。"
            )
        )

    def _update_browser_clipboard_controls(
        self,
        enabled: bool | None = None,
    ) -> None:
        checked = (
            self.browser_clipboard_auto_clear_checkbox.isChecked()
            if enabled is None
            else bool(enabled)
        )
        if hasattr(self, "browser_clipboard_seconds_spin"):
            self.browser_clipboard_seconds_spin.setEnabled(checked)

    def _ball_size_changed(self, value: int) -> None:
        self.assistant_ball_size_value_label.setText(f"{value} px")
        self.assistant_ball_size_preview.emit(value)

    def set_screen_consent_state(self, granted: bool) -> None:
        self._screen_consent_granted = bool(granted)
        self.screen_consent_label.setText(
            "已同意：可按快捷键截取当前屏幕并发送给 DeepSeek。"
            if granted
            else "尚未同意：快捷键不会截屏，只会显示隐私说明。"
        )
        self.screen_revoke_button.setEnabled(granted)
        if granted:
            self.screen_revoke_button.setText("撤销同意")
        else:
            self.screen_revoke_button.setText("已撤销")

    def _revoke_screen_consent(self) -> None:
        self.set_screen_consent_state(False)
        self.screen_consent_revoked.emit()

    def set_browser_screen_consent_state(self, granted: bool) -> None:
        self._browser_screen_capture_consent_version = 1 if granted else 0
        self.browser_screen_consent_label.setText(
            "已同意：浏览器模式截图只复制到剪贴板，不发送网络请求。"
            if granted
            else "尚未同意：浏览器模式不会截屏，只会显示独立隐私说明。"
        )
        self.browser_screen_revoke_button.setEnabled(bool(granted))
        self.browser_screen_revoke_button.setText(
            "撤销浏览器截图复制同意"
            if granted
            else "浏览器截图复制同意已撤销"
        )

    def set_browser_voice_consent_state(self, granted: bool) -> None:
        self._browser_voice_consent_version = 1 if granted else 0
        self.browser_voice_consent_label.setText(
            "已同意：本地转写文字只复制到剪贴板，不自动粘贴或发送。"
            if granted
            else "尚未同意：浏览器模式语音按钮不会启动麦克风。"
        )
        self.browser_voice_revoke_button.setEnabled(bool(granted))
        self.browser_voice_revoke_button.setText(
            "撤销浏览器语音复制同意"
            if granted
            else "浏览器语音复制同意已撤销"
        )

    def set_voice_consent_state(self, granted: bool) -> None:
        self._voice_consent_granted = bool(granted)
        self.voice_consent_label.setText(
            "已同意：可手动开始麦克风录音并在本机离线转写。"
            if granted
            else "尚未同意：语音按钮和自动聆听不会启动麦克风。"
        )
        self.voice_revoke_button.setEnabled(granted)
        self.voice_revoke_button.setText(
            "撤销麦克风同意" if granted else "麦克风同意已撤销"
        )

    def set_voice_model_status(
        self,
        installed: bool,
        message: str,
    ) -> None:
        self.voice_model_status_label.setText(
            ("已安装：" if installed else "未安装：") + message
        )

    def refresh_microphone_devices(
        self,
        devices,
        selected_name: str,
    ) -> None:
        self.microphone_combo.blockSignals(True)
        self.microphone_combo.clear()
        self.microphone_combo.addItem("系统默认输入", "")
        for device in devices:
            self.microphone_combo.addItem(device.label, device.name)
        self._set_combo_data(self.microphone_combo, selected_name)
        self.microphone_combo.blockSignals(False)

    def _revoke_voice_consent(self) -> None:
        self.set_voice_consent_state(False)
        self.voice_consent_revoked.emit()

    def _update_voice_controls(self, enabled: bool) -> None:
        for widget in (
            self.voice_auto_listen_checkbox,
            self.voice_auto_send_checkbox,
            self.voice_start_tone_checkbox,
            self.microphone_combo,
            self.voice_language_combo,
            self.voice_silence_spin,
            self.voice_max_record_spin,
        ):
            widget.setEnabled(bool(enabled))

    @staticmethod
    def _set_combo_data(combo: QComboBox, value: str) -> None:
        index = combo.findData(value)
        if index < 0 and value:
            combo.addItem(f"{value}（当前不可用）", value)
            index = combo.count() - 1
        combo.setCurrentIndex(max(0, index))

    @property
    def hotkeys_valid(self) -> bool:
        return self._hotkeys_valid

    def _validate_hotkey_editors(self) -> None:
        parsed: dict[tuple[int, int], str] = {}
        duplicate_labels: dict[str, str] = {}
        valid = True
        for definition in HOTKEY_DEFINITIONS:
            editor = self.hotkey_editors[definition.key]
            editor.clear_error()
            try:
                spec = parse_hotkey(editor.value())
            except HotkeyConfigError as exc:
                editor.set_error(str(exc))
                valid = False
                continue
            signature = (spec.modifiers, spec.virtual_key)
            other_label = parsed.get(signature)
            if other_label is not None:
                editor.set_error(f"与{other_label}使用了相同组合键。")
                duplicate_labels[definition.key] = other_label
                valid = False
                continue
            parsed[signature] = definition.label

        for key, other_label in duplicate_labels.items():
            other_key = next(
                definition.key
                for definition in HOTKEY_DEFINITIONS
                if definition.label == other_label
            )
            self.hotkey_editors[other_key].set_error(
                f"与{HOTKEY_BY_KEY[key].label}使用了相同组合键。"
            )
        self._hotkeys_valid = valid
        self.save_button.setEnabled(valid)

    def _handle_hotkey_invalid(self, message: str) -> None:
        self._hotkeys_valid = False
        if hasattr(self, "save_button"):
            self.save_button.setEnabled(False)

    def focus_api_key(
        self,
        reason: Qt.FocusReason = Qt.FocusReason.OtherFocusReason,
    ) -> None:
        self.tabs.setCurrentIndex(PAGE_ACCESS)
        self.scroll_areas[PAGE_ACCESS].verticalScrollBar().setValue(0)
        self.api_key_edit.setFocus(reason)
        self.api_key_edit.deselect()
        self.api_key_edit.setCursorPosition(len(self.api_key_edit.text()))

    def flash_saved(self) -> None:
        self.save_button.setText("已保存 ✓")
        QTimer.singleShot(1200, lambda: self.save_button.setText("保存"))

    def set_status(self, message: str, is_error: bool = False) -> None:
        self.status_label.setProperty("error", is_error)
        self.status_label.setText(message)
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)
        self.status_label.show()

    def clear_status(self) -> None:
        self.status_label.clear()
        self.status_label.hide()

    def _toggle_key_visibility(self) -> None:
        if self.api_key_edit.echoMode() == QLineEdit.EchoMode.Password:
            self.api_key_edit.setEchoMode(QLineEdit.EchoMode.Normal)
            self.key_toggle_button.setText("隐藏")
        else:
            self.api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
            self.key_toggle_button.setText("显示")
