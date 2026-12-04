"""Render avatar comparison sheets inside the Windows development VM."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"C:\Users\LOCAL_USER\work\merged")
PY = ROOT / "app" / ".venv" / "Scripts" / "python.exe"
OUT = ROOT / "docs" / "baseline" / "p4" / "avatars"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for scale in (1, 2, 3):
        for theme in ("light", "dark"):
            env = dict(os.environ)
            env["QT_SCALE_FACTOR"] = str(scale)
            subprocess.run(
                [str(PY), str(ROOT / "tools" / "vm" / "render_avatars.py"),
                 "--theme", theme, "--scale", str(scale),
                 "--out", str(OUT)],
                check=True, env=env, cwd=ROOT,
            )
    print("AVATARS DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())