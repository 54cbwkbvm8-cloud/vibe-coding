"""Generate requirements-hashes.txt from requirements.lock + a wheelhouse.

Every hash is recomputed from the wheel file that was verified against the
PyPI JSON API, so the lock is tied to the exact bytes we install.
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

WHEEL_RE = re.compile(
    r"^(?P<name>[^-]+)-(?P<version>[^-]+)-"
    r"(?P<python>[^-]+)-(?P<abi>[^-]+)-(?P<platform>[^-]+)\.whl$"
)


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_lock(path: Path) -> list[tuple[str, str]]:
    items = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "==" not in line:
            continue
        name, version = line.split("==", 1)
        items.append((name.strip(), version.strip()))
    return items


def main() -> int:
    lock = Path(sys.argv[1])
    wheels = Path(sys.argv[2])
    out = Path(sys.argv[3])

    available: dict[tuple[str, str], Path] = {}
    for wheel in wheels.glob("*.whl"):
        match = WHEEL_RE.match(wheel.name)
        if not match:
            continue
        key = (normalize(match.group("name")), match.group("version"))
        available.setdefault(key, wheel)

    lines: list[str] = []
    missing: list[str] = []
    for name, version in parse_lock(lock):
        wheel = available.get((normalize(name), version))
        if wheel is None:
            missing.append(f"{name}=={version}")
            continue
        digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
        lines.append(f"{name}=={version} \\")
        lines.append(f"    --hash=sha256:{digest}")
        lines.append("")

    out.write_text("\n".join(lines), encoding="utf-8")
    if missing:
        print("missing wheels: " + ", ".join(missing), file=sys.stderr)
        return 1
    print(f"wrote {out} with {len(lines) // 3} packages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())