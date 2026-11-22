"""Custom user / Naiwa avatars: safe assets, runtime paths, crisp pixmaps."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QIcon, QImage
from PySide6.QtWidgets import QApplication

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

try:  # noqa: E402
    from .qt_cleanup import cleanup_qtwidgets
except ImportError:
    from qt_cleanup import cleanup_qtwidgets

from ai_quiz_overlay.config import PersonalizationConfig  # noqa: E402
from ai_quiz_overlay.personalization_runtime import (  # noqa: E402
    BrandRuntime,
    current_brand_runtime,
    runtime_from_personalization,
    set_brand_runtime,
)
from ai_quiz_overlay.services import personalization_assets  # noqa: E402
from ai_quiz_overlay.services.personalization_assets import (  # noqa: E402
    PersonalizationAssetDraft,
)
from ai_quiz_overlay.ui.brand_assets import (  # noqa: E402
    load_avatar_icon,
    naiwa_avatar_pixmap,
    user_avatar_pixmap,
)


def _image(width: int = 640, height: int = 480) -> QImage:
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(QColor("#c8a24a"))
    image.setText("Comment", "private-location-metadata")
    return image


class AvatarAssetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_avatar_assets_are_circles_without_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "assets"
            with mock.patch.object(
                personalization_assets,
                "personalization_directory",
                return_value=root,
            ):
                draft = PersonalizationAssetDraft()
                try:
                    user = draft.stage_avatar("user", _image())
                    naiwa = draft.stage_avatar("naiwa", _image())
                    self.assertNotEqual(user, naiwa)
                    self.assertTrue(user.startswith("avatar-user-"))
                    self.assertTrue(naiwa.startswith("avatar-naiwa-"))
                    image = QImage(str(draft.preview_path(user)))
                    self.assertEqual(image.size(), QSize(1024, 1024))
                    self.assertEqual(image.pixelColor(0, 0).alpha(), 0)
                    self.assertEqual(image.pixelColor(120, 512).alpha(), 255)
                    self.assertFalse(image.text())
                    draft.commit()
                    self.assertTrue((root / user).is_file())
                    self.assertTrue((root / naiwa).is_file())
                finally:
                    draft.discard()

    def test_runtime_resolves_custom_and_missing_avatar_assets(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "user.png").write_bytes(b"x")
            (root / "naiwa.png").write_bytes(b"y")
            runtime = runtime_from_personalization(
                PersonalizationConfig(
                    user_avatar_asset="user.png",
                    naiwa_avatar_asset="naiwa.png",
                ),
                asset_directory=root,
            )
            self.assertEqual(runtime.user_avatar_path, root / "user.png")
            self.assertEqual(runtime.naiwa_avatar_path, root / "naiwa.png")
            missing = runtime_from_personalization(
                PersonalizationConfig(
                    user_avatar_asset="gone.png",
                    naiwa_avatar_asset="",
                ),
                asset_directory=root,
            )
            self.assertIsNone(missing.user_avatar_path)
            self.assertIsNone(missing.naiwa_avatar_path)

    def test_avatar_icon_contains_1x_2x_3x(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "avatar.png"
            self.assertTrue(_image().save(str(path), "PNG"))
            icon = load_avatar_icon(str(path), 28)
            sizes = {(size.width(), size.height()) for size in icon.availableSizes()}
            self.assertIn((28, 28), sizes)
            self.assertIn((84, 84), sizes)

    def test_default_and_custom_pixmaps(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "avatar.png"
            self.assertTrue(_image().save(str(path), "PNG"))
            original = current_brand_runtime()
            try:
                set_brand_runtime(
                    BrandRuntime(
                        interface_name="奶蛙",
                        software_name="奶蛙",
                        app_icon_path=Path("missing.ico"),
                        title_logo_path=None,
                        ball_image_path=None,
                        background_path=None,
                        background_mode="cover",
                        background_blur=0,
                        background_dim=40,
                        revision=1,
                        user_avatar_path=path,
                        naiwa_avatar_path=path,
                    )
                )
                user = user_avatar_pixmap(28)
                naiwa = naiwa_avatar_pixmap(36)
                self.assertIsNotNone(user)
                self.assertAlmostEqual(
                    user.width() / user.devicePixelRatio(), 28, places=1)
                self.assertAlmostEqual(
                    naiwa.width() / naiwa.devicePixelRatio(), 36, places=1)
            finally:
                set_brand_runtime(original)

    def test_default_user_avatar_is_none_so_the_linear_icon_remains(self) -> None:
        original = current_brand_runtime()
        try:
            default = runtime_from_personalization(PersonalizationConfig())
            set_brand_runtime(default)
            self.assertIsNone(user_avatar_pixmap(28))
            naiwa = naiwa_avatar_pixmap(28)
            self.assertFalse(naiwa.isNull())
        finally:
            set_brand_runtime(original)


class AvatarIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_main_window_status_and_messages_use_custom_avatars(self) -> None:
        from ai_quiz_overlay.branding import asset_path
        from ai_quiz_overlay.services.conversation_store import ConversationStore
        from ai_quiz_overlay.ui.main_window import MainWindow

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "avatar.png"
            self.assertTrue(_image().save(str(path), "PNG"))
            original = current_brand_runtime()
            try:
                runtime = BrandRuntime(
                    interface_name="奶蛙",
                    software_name="奶蛙",
                    app_icon_path=asset_path("brand", "app_icon.ico"),
                    title_logo_path=None,
                    ball_image_path=None,
                    background_path=None,
                    background_mode="cover",
                    background_blur=0,
                    background_dim=40,
                    revision=2,
                    user_avatar_path=path,
                    naiwa_avatar_path=path,
                )
                set_brand_runtime(runtime)
                window = MainWindow(ConversationStore())
                window.apply_brand(runtime)
                user_bubble = window.message_list.add_user("你好")
                bubble = window.message_list.add_stream()
                self.assertIsNotNone(user_bubble.user_avatar._pixmap)
                self.assertIsNotNone(bubble.avatar._pixmap)
                self.assertIsNotNone(window.sidebar.status.avatar._pixmap)
                self.assertIsNotNone(window.sidebar.logo._pixmap)
                window.deleteLater()
            finally:
                set_brand_runtime(original)


class AvatarWidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_avatar_widget_clips_to_a_circle(self) -> None:
        from ai_quiz_overlay.ui.chat.avatar import Avatar

        image = QImage(64, 64, QImage.Format.Format_ARGB32)
        image.fill(QColor("#333333"))
        avatar = Avatar("", 28)
        from PySide6.QtGui import QPixmap

        avatar.set_pixmap(QPixmap.fromImage(image))
        avatar.show()
        self.app.processEvents()
        rendered = avatar.grab().toImage()
        self.assertEqual(rendered.pixelColor(0, 0).alpha(), 0)
        self.assertEqual(
            rendered.pixelColor(rendered.width() // 2,
                                rendered.height() // 2).alpha(),
            255,
        )
        avatar.hide()


if __name__ == "__main__":
    unittest.main()


def tearDownModule() -> None:
    cleanup_qtwidgets()
