"""Independent official browser component entry point."""

from __future__ import annotations

import sys


def run() -> int:
    from official_web_browser_host import run_browser, self_check

    if sys.argv[1:] == ["--self-check"]:
        return self_check()
    if "--browser-mode" in sys.argv[1:]:
        return run_browser()
    return 2


if __name__ == "__main__":
    raise SystemExit(run())
