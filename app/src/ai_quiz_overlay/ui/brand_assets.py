"""Qt loaders for the multi-resolution logo and Windows application icon."""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QApplication

from ..branding import asset_path
from ..personalization_runtime import current_brand_runtime


LOGO_LOGICAL_SIZE = 28


@lru_cache(maxsize=16)
def load_logo_icon(path: str = "", logical_size: int = LOGO_LOGICAL_SIZE) -> QIcon:
    """Load 1x/2x/3x logo images into one DPI-aware QIcon."""
    icon = QIcon()
    for scale in (1, 2, 3):
        source_path = path or str(
            asset_path("brand", f"logo@{scale}x.png")
        )
        pixmap = QPixmap(source_path)
        if pixmap.isNull():
            raise FileNotFoundError(f"Missing logo asset for scale {scale}x")
        if path or logical_size != LOGO_LOGICAL_SIZE:
            pixmap = pixmap.scaled(
                logical_size * scale,
                logical_size * scale,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        pixmap.setDevicePixelRatio(float(scale))
        icon.addPixmap(pixmap)
    return icon


@lru_cache(maxsize=8)
def load_app_icon(path: str = "") -> QIcon:
    """Load the multi-size Windows ICO used by the window, tray, and exe."""
    source = path or str(
        current_brand_runtime().app_icon_path
    )
    icon = QIcon(source)
    if icon.isNull():
        raise FileNotFoundError("Missing assets/brand/app_icon.ico")
    return icon


def _device_ratio() -> float:
    screen = QApplication.primaryScreen()
    return screen.devicePixelRatio() if screen is not None else 1.0


def title_logo_pixmap(logical_size: int = LOGO_LOGICAL_SIZE) -> QPixmap:
    """Return the logo at a logical size for the current display."""
    custom_path = current_brand_runtime().title_logo_path
    return load_logo_icon(
        str(custom_path) if custom_path is not None else "",
        logical_size,
    ).pixmap(
        QSize(logical_size, logical_size),
        _device_ratio(),
    )


@lru_cache(maxsize=16)
def load_avatar_icon(path: str, logical_size: int = 28) -> QIcon:
    """Load a safely re-encoded avatar PNG into a 1x/2x/3x QIcon."""
    icon = QIcon()
    for scale in (1, 2, 3):
        pixmap = QPixmap(path)
        if pixmap.isNull():
            raise FileNotFoundError("Missing avatar asset")
        edge = logical_size * scale
        pixmap = pixmap.scaled(
            edge,
            edge,
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        if pixmap.width() != edge or pixmap.height() != edge:
            pixmap = pixmap.copy(
                max(0, (pixmap.width() - edge) // 2),
                max(0, (pixmap.height() - edge) // 2),
                edge,
                edge,
            )
        pixmap.setDevicePixelRatio(float(scale))
        icon.addPixmap(pixmap)
    return icon


def naiwa_avatar_pixmap(logical_size: int = 28) -> QPixmap:
    runtime = current_brand_runtime()
    if runtime.naiwa_avatar_path is None:
        return title_logo_pixmap(logical_size)
    return load_avatar_icon(
        str(runtime.naiwa_avatar_path), logical_size
    ).pixmap(QSize(logical_size, logical_size), _device_ratio())


def user_avatar_pixmap(logical_size: int = 28) -> QPixmap | None:
    runtime = current_brand_runtime()
    if runtime.user_avatar_path is None:
        return None
    return load_avatar_icon(
        str(runtime.user_avatar_path), logical_size
    ).pixmap(QSize(logical_size, logical_size), _device_ratio())
