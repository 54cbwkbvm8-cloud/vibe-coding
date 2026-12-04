"""Run every soft-palette render inside the Windows development VM."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"C:\Users\LOCAL_USER\work\merged")
PY = ROOT / "app" / ".venv" / "Scripts" / "python.exe"
OUT = ROOT / "docs" / "baseline" / "p4" / "color-review-v2"
PRESETS = ("qing", "gengqing", "jidan")


def run(args: list[str], scale: int) -> None:
    env = dict(os.environ)
    env["QT_SCALE_FACTOR"] = str(scale)
    print("RUN", " ".join(args), "scale", scale, flush=True)
    subprocess.run([str(PY), *args], check=True, env=env, cwd=ROOT)


def main() -> int:
    for scale, sub in ((1, "1x"), (2, "2x")):
        target = OUT / sub
        target.mkdir(parents=True, exist_ok=True)
        for theme in ("light", "dark"):
            for preset in PRESETS:
                run([str(ROOT / "tools" / "vm" / "render_softness.py"),
                     "--preset", preset, "--theme", theme,
                     "--out", str(target)], scale)
            if scale == 1:
                run([str(ROOT / "tools" / "vm" / "render_softness.py"),
                     "--legacy",
                     str(ROOT / "tools" / "vm" / "data" / "soft-before-tokens.json"),
                     "--theme", theme, "--out", str(target)], 1)
            run([str(ROOT / "tools" / "vm" / "render_state_matrix.py"),
                 "--preset", "jidan", "--theme", theme,
                 "--scale", str(scale), "--out", str(target)], scale)
    for theme in ("light", "dark"):
        run([str(ROOT / "tools" / "vm" / "compose_softness.py"),
             "--dir", str(OUT / "1x"), "--theme", theme], 1)
    print("SOFTNESS DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())