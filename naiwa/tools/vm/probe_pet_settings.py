"""Live bridge probe for the pet settings page (backup/restore settings.ini)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))
from ai_quiz_overlay.services.pet_settings import PetSettingsService  # noqa: E402

PET = ROOT / "pet-src"
EXE = PET / "奶蛙桌宠.exe"
SETTINGS = Path(os.environ["LOCALAPPDATA"]) / "NaiwaDesktopPet" / "settings.ini"
BACKUP = SETTINGS.with_suffix(".probe-backup")


def main() -> int:
    if BACKUP.exists():
        BACKUP.unlink()
    if SETTINGS.exists():
        shutil.copy2(SETTINGS, BACKUP)
    proc = subprocess.Popen([str(EXE), "--bridge"], cwd=str(PET))
    service = PetSettingsService()
    data = None
    try:
        for _ in range(40):
            data = service.connect(300)
            if data:
                break
            time.sleep(0.25)
        print("CONNECTED", bool(data))
        if not data:
            print("QUERY_BEFORE", data)
            return 1
        print("BEFORE", {k: data.get(k) for k in (
            "scale", "sound", "volume", "autohide", "click_chat",
            "double_click_actions", "click_delay_ms")})
        applied = service.apply({
            "scale": 90, "sound": False, "volume": 40,
            "autohide": False, "click_chat": False,
            "double_click_actions": False, "click_delay_ms": 550,
        })
        print("APPLIED", applied)
        after = service.query(800)
        print("AFTER", {k: after.get(k) for k in (
            "scale", "sound", "volume", "autohide", "click_chat",
            "double_click_actions", "click_delay_ms")} if after else None)
        ok = bool(after) and after.get("click_delay_ms") == 550 \
            and after.get("click_chat") is False and after.get("autohide") is False
        print("RESULT", "PASS" if ok else "FAIL")
        return 0 if ok else 1
    finally:
        service.close()
        try:
            subprocess.run([str(EXE), "--quit"], cwd=str(PET), timeout=5)
        except Exception:
            pass
        time.sleep(0.8)
        if proc.poll() is None:
            proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        if BACKUP.exists():
            shutil.copy2(BACKUP, SETTINGS)
            BACKUP.unlink()


if __name__ == "__main__":
    raise SystemExit(main())
