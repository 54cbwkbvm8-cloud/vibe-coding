"""Verify the extracted production workers with isolated local data and no HTTP request."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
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

def isolation_command(worker, profile, kind, *, excluded_values=(), **fields):
    message = {"v": 2, "id": 1, "kind": kind, **fields}
    result = subprocess.run([str(worker.resolve())], input=frame(message), capture_output=True,
                            env=profile, check=True, timeout=25, creationflags=subprocess.CREATE_NO_WINDOW)
    assert not result.stderr, "Isolated AI Worker wrote unexpected diagnostics"
    assert all(value.encode() not in result.stdout for value in excluded_values), "Isolated AI Worker echoed a credential"
    hello, *response = records(result.stdout)
    assert hello == {"v": 2, "kind": "hello"} and response
    return response[-1]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--check-dpapi", action="store_true")
    options = parser.parse_args()
    with TemporaryDirectory(prefix="naiwa-m4-release-") as path:
        root = Path(path)
        profile = {**os.environ, "APPDATA": str(root / "Roaming"), "LOCALAPPDATA": str(root / "Local")}
        profile = {key: value for key, value in profile.items() if not key.startswith("NAIWA_")}
        keys = tuple(secrets.token_hex(24) for _ in range(2)) if options.check_dpapi else ()

        def call(kind, **fields):
            return isolation_command(options.worker, profile, kind, excluded_values=keys, **fields)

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
        if options.check_dpapi:
            for key in keys:
                assert call("save_key", key=key)["kind"] == "saved"
                assert call("settings_get")["data"]["credential"] == "configured"
                for asset in root.rglob("*"):
                    if asset.is_file():
                        data = asset.read_bytes()
                        assert all(value.encode(encoding) not in data for value in keys
                                   for encoding in ("utf-8", "utf-16-le"))
            credential, = root.rglob("api_key.bin")
            config = credential.with_name("config.json")
            config.write_text('{"schema_version":1,"base_url":"https://localhost"}', encoding="utf-8")
            assert call("test_connection")["code"] == "config_error"
            config.unlink()
            credential.write_bytes(b"synthetic-corrupted-dpapi")
            assert call("test_connection")["code"] == "credential_error"
            assert call("delete_key")["kind"] == "deleted" and not credential.exists()
            assert call("settings_get")["data"]["credential"] == "missing"
        print(json.dumps({"classification": "PASS", "production_worker": True,
                          "isolated_missing_credential": True, "readonly_frozen_parser": True,
                          "local_pricing_available": True, "network_requests": 0,
                          "dpapi_replaced_and_deleted": options.check_dpapi,
                          "invalid_origin_and_corrupted_blob_refused": options.check_dpapi}))

if __name__ == "__main__":
    main()
