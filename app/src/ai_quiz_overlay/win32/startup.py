"""Windows login startup entry for the main application (not the pet)."""

from __future__ import annotations

import sys
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
MAIN_VALUE = "NaiwaGlory"
PET_VALUE = "NaiwaDesktopPet"


def startup_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{Path(sys.executable).resolve()}"'
    script = Path(sys.argv[0]).resolve()
    python = Path(sys.executable)
    pythonw = python.with_name("pythonw.exe")
    executable = pythonw if pythonw.exists() else python
    return f'"{executable}" "{script}"'


def main_startup_enabled() -> bool:
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, MAIN_VALUE)
        return True
    except OSError:
        return False


def set_main_startup(enabled: bool) -> bool:
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                            winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, MAIN_VALUE, 0, winreg.REG_SZ,
                                  startup_command())
                # One startup entry for the whole product: the main program.
                try:
                    winreg.DeleteValue(key, PET_VALUE)
                except OSError:
                    pass
            else:
                for name in (MAIN_VALUE, PET_VALUE):
                    try:
                        winreg.DeleteValue(key, name)
                    except OSError:
                        pass
        return True
    except OSError:
        return False
