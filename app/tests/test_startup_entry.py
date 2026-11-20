"""The main-program login entry must replace the old pet-only entry."""

from __future__ import annotations

import sys
import types
import unittest
from pathlib import Path
from unittest import mock

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from ai_quiz_overlay.win32 import startup  # noqa: E402


class _Key:
    def __init__(self, values: dict[str, str]) -> None:
        self.values = values

    def __enter__(self):
        return self

    def __exit__(self, *_exc) -> None:
        return None


class FakeWinreg(types.ModuleType):
    HKEY_CURRENT_USER = object()
    KEY_SET_VALUE = 2
    REG_SZ = 1

    def __init__(self) -> None:
        super().__init__("winreg")
        self.values: dict[str, str] = {}
        self.deleted: list[str] = []

    def OpenKey(self, _root, _path, _reserved=0, _access=0):
        return _Key(self.values)

    def QueryValueEx(self, _key, name):
        if name not in self.values:
            raise FileNotFoundError(name)
        return self.values[name], self.REG_SZ

    def SetValueEx(self, key, name, _reserved, _kind, value) -> None:
        key.values[name] = value

    def DeleteValue(self, key, name) -> None:
        self.deleted.append(name)
        key.values.pop(name, None)


class StartupEntryTests(unittest.TestCase):
    def test_main_entry_is_written_and_pet_entry_is_removed(self) -> None:
        fake = FakeWinreg()
        fake.values["NaiwaDesktopPet"] = '"C:\\old\\pet.exe"'
        with mock.patch.object(sys, "platform", "win32"), \
                mock.patch.dict(sys.modules, {"winreg": fake}):
            self.assertTrue(startup.set_main_startup(True))
            self.assertIn(startup.MAIN_VALUE, fake.values)
            self.assertIn(startup.PET_VALUE, fake.deleted)
            self.assertTrue(startup.main_startup_enabled())

    def test_disabling_removes_both_entries(self) -> None:
        fake = FakeWinreg()
        fake.values[startup.MAIN_VALUE] = '"C:\\app.exe"'
        fake.values[startup.PET_VALUE] = '"C:\\pet.exe"'
        with mock.patch.object(sys, "platform", "win32"), \
                mock.patch.dict(sys.modules, {"winreg": fake}):
            self.assertTrue(startup.set_main_startup(False))
            self.assertNotIn(startup.MAIN_VALUE, fake.values)
            self.assertNotIn(startup.PET_VALUE, fake.values)
            self.assertFalse(startup.main_startup_enabled())

    def test_non_windows_is_a_noop(self) -> None:
        with mock.patch.object(sys, "platform", "darwin"):
            self.assertFalse(startup.main_startup_enabled())
            self.assertFalse(startup.set_main_startup(True))


if __name__ == "__main__":
    unittest.main()