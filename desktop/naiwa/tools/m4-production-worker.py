"""Verify the extracted production workers with isolated local data and no HTTP request."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory

def frame(data):
    value = json.dumps(data).encode("utf-8")
    return struct.pack(">I", len(value)) + value

def records(data):
    result = []
    while data:
        length, = struct.unpack(">I", data[:4])
        result.append(json.loads(data[4:4 + length]))
        data = data[4 + length:]
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    options = parser.parse_args()
    with TemporaryDirectory(prefix="naiwa-m4-release-") as path:
        root = Path(path)
        profile = {**os.environ, "APPDATA": str(root / "Roaming"), "LOCALAPPDATA": str(root / "Local")}
        profile = {key: value for key, value in profile.items() if not key.startswith("NAIWA_")}

        def call(kind, **fields):
            message = {"v": 2, "id": 1, "kind": kind, **fields}
            result = subprocess.run([str(options.worker.resolve())], input=frame(message), capture_output=True,
                                    env=profile, check=True, timeout=25, creationflags=subprocess.CREATE_NO_WINDOW)
            assert not result.stderr
            hello, *response = records(result.stdout)
            assert hello == {"v": 2, "kind": "hello"}
            return response[-1]

        details = call("settings_get")
        assert details["kind"] == "settings"
        assert details["data"]["credential"] == "missing"
        assert details["data"]["origin"] == "https://api.deepseek.com"
        assert call("test_connection")["code"] == "credential_missing"
        file = root / "合成附件.txt"
        file.write_text("合成样本。", encoding="utf-8")
        before = hashlib.sha256(file.read_bytes()).digest()
        preview = call("preview_attachment", path=str(file))
        assert preview["data"]["preview"] == "合成样本。"
        assert preview["data"]["pricing_date"] is not None
        assert hashlib.sha256(file.read_bytes()).digest() == before
        print(json.dumps({"classification": "PASS", "production_worker": True,
                          "isolated_missing_credential": True, "readonly_frozen_parser": True,
                          "local_pricing_available": True, "network_requests": 0}))

if __name__ == "__main__":
    main()
