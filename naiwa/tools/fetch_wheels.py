"""Download the exact pinned wheels from PyPI for offline Windows installs.

Usage:
    python3 tools/fetch_wheels.py app/requirements.lock vendor/wheels

The script reads only the package names and versions from the lock file, asks
the PyPI JSON API for that version's files, picks a Windows x64 wheel (or a
universal wheel), verifies its SHA-256 from the API response, and saves it.
"""

from __future__ import annotations

import hashlib
import json
import ssl
import sys
import time
import urllib.request
from pathlib import Path

try:
    import certifi

    _CA_BUNDLE = certifi.where()
except Exception:  # pragma: no cover - fallback for stock macOS Python
    _CA_BUNDLE = "/etc/ssl/cert.pem"

_SSL_CONTEXT = ssl.create_default_context(cafile=_CA_BUNDLE)


def parse_lock(path: Path) -> list[tuple[str, str]]:
    items: list[tuple[str, str]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "==" not in line:
            continue
        name, version = line.split("==", 1)
        items.append((name.strip(), version.strip()))
    return items


def rank(filename: str) -> tuple[int, int, int]:
    lower = filename.lower()
    platform = 0 if "win_amd64" in lower else 1
    abi = 0 if "cp311" in lower else (1 if "abi3" in lower else 2)
    return (platform, abi, len(lower))


def pick_file(files: list[dict]) -> dict | None:
    wheels = [
        f
        for f in files
        if f.get("packagetype") == "bdist_wheel"
        and not f.get("yanked", False)
        and f["filename"].lower().endswith(".whl")
        and (
            "win_amd64" in f["filename"].lower()
            or "none-any" in f["filename"].lower()
        )
    ]
    if not wheels:
        return None
    wheels.sort(key=lambda f: rank(f["filename"]))
    return wheels[0]


OFFICIAL_PREFIX = "https://files.pythonhosted.org"
MIRROR_PREFIX = "https://pypi.tuna.tsinghua.edu.cn"


def _fetch(url: str, seconds: float) -> bytes:
    request = urllib.request.Request(
        url, headers={"User-Agent": "naiwa-fusion-wheelhouse"}
    )
    with urllib.request.urlopen(
        request, timeout=30, context=_SSL_CONTEXT
    ) as response:
        total = int(response.headers.get("Content-Length") or 0)
        buffer = bytearray()
        started = time.monotonic()
        while True:
            chunk = response.read(256 * 1024)
            if not chunk:
                break
            buffer.extend(chunk)
            elapsed = time.monotonic() - started
            if elapsed > seconds and (
                total <= 0 or len(buffer) < total * 0.6
            ):
                raise TimeoutError(f"too slow after {elapsed:.1f}s")
        return bytes(buffer)


def download(url: str, target: Path, expected: str) -> None:
    # The official CDN is very slow from this network, so try the Tsinghua
    # mirror first and fall back to the official URL. The SHA-256 always comes
    # from the PyPI JSON API, so a mirror cannot substitute a different file.
    mirror = url.replace(OFFICIAL_PREFIX, MIRROR_PREFIX)
    try:
        data = _fetch(mirror, 120.0) if mirror != url else _fetch(url, 120.0)
    except Exception:
        data = _fetch(url, 300.0)
    actual = hashlib.sha256(data).hexdigest()
    if actual != expected:
        raise RuntimeError(
            f"sha256 mismatch for {target.name}: {actual} != {expected}"
        )
    target.write_bytes(data)


def main() -> int:
    lock = Path(sys.argv[1])
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)

    missing: list[str] = []
    for name, version in parse_lock(lock):
        api = f"https://pypi.org/pypi/{name}/{version}/json"
        with urllib.request.urlopen(api, timeout=60, context=_SSL_CONTEXT) as response:
            payload = json.load(response)
        chosen = pick_file(payload.get("urls", []))
        if chosen is None:
            missing.append(f"{name}=={version}")
            continue
        target = out / chosen["filename"]
        digest = chosen["digests"]["sha256"]
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == digest:
            print(f"cached  {target.name}")
            continue
        print(f"fetch   {target.name}")
        download(chosen["url"], target, digest)
        print(f"ok      {target.name}")

    if missing:
        print("missing wheels for: " + ", ".join(missing), file=sys.stderr)
        return 1
    print("done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())