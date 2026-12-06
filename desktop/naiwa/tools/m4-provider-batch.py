"""Headless acceptance of the frozen worker and original parser through a loopback HTTP service."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "app/tests"))
from ai_http_fixture import synthetic_http
from test_ai_service import pack, receive

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    options = parser.parse_args()
    started = time.monotonic()
    counts = Counter()
    durations = []
    with TemporaryDirectory(prefix="naiwa-m4-frozen-") as directory:
        root = Path(directory)
        attachment = root / "合成附件.txt"
        attachment.write_text("合成数据，测试只读文件内容。", encoding="utf-8")
        original = hashlib.sha256(attachment.read_bytes()).digest()

        def scenario(payload):
            text = payload["messages"][-1]["content"]
            return "between_chunks" if text.startswith("cancel") else 429 if text.startswith("rate") else "answer"

        with synthetic_http(scenario) as (origin, network, _):
            env = {**os.environ, "APPDATA": str(root / "Roaming"), "LOCALAPPDATA": str(root / "Local"),
                   "NAIWA_M2_FIXTURE_ORIGIN": origin, "NAIWA_M4_FIXTURE": "1"}

            def run(kind, *, cancel=False, **fields):
                start = time.monotonic()
                command = {"v": 2, "id": 1, "kind": kind, **fields}
                with subprocess.Popen([str(options.worker.resolve())], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, env=env, creationflags=subprocess.CREATE_NO_WINDOW) as child:
                    try:
                        assert receive(child.stdout) == {"v": 2, "kind": "hello"}
                        child.stdin.write(pack(command))
                        child.stdin.flush()
                        first = receive(child.stdout)
                        if kind == "start":
                            assert first["kind"] == "accepted"
                            first = receive(child.stdout)
                            if cancel:
                                assert first["kind"] == "chunk"
                                child.stdin.write(pack({"v": 2, "id": 1, "session": 2, "kind": "cancel"}))
                                child.stdin.flush()
                            while first["kind"] == "chunk":
                                first = receive(child.stdout)
                        child.stdin.close()
                        assert child.wait(timeout=10) == 0
                        assert child.stdout.read() == b""
                        assert child.stderr.read() == b""
                    finally:
                        if child.poll() is None:
                            child.kill()
                    durations.append(time.monotonic()-start)
                    return first

            assert run("save_key", key="isolated-synthetic-credential")["kind"] == "saved"
            assert run("settings_get")["data"]["credential"] == "configured"
            config = {"schema_version": 1, "model": "deepseek-flash", "mode": "global_assistant",
                      "timeout_seconds": 5, "system_prompt": None}
            assert run("settings_update", settings=config)["data"]["mode"] == "global_assistant"
            assert run("test_connection")["kind"] == "connection_tested"
            for i in range(30):
                reply = run("preview_attachment", path=str(attachment))
                assert reply["data"]["state"] == "ok"
                counts["attachment_preview"] += 1
            assert hashlib.sha256(attachment.read_bytes()).digest() == original
            attached = [{"path": str(attachment), "signature": reply["data"]["signature"]}]
            for label, count, terminal in (("answer", 100, "completed"), ("cancel", 30, "cancelled"), ("rate", 20, "failed")):
                for i in range(count):
                    extra = {"attachments": attached} if label == "answer" and i == 0 else {}
                    result = run("start", cancel=label == "cancel", session=2,
                                 text=f"{label} 合成请求", history=[], **extra)
                    assert result["kind"] == terminal
                    if label == "rate":
                        assert result["code"] == "rate_limited"
                    counts[terminal] += 1
            assert len(network) == 151
            assert "合成数据，测试只读文件内容。" in network[1]["messages"][-1]["content"]
            assert run("delete_key")["kind"] == "deleted"
            assert run("settings_get")["data"]["credential"] == "missing"
    print(json.dumps({"classification": "PASS", "scope": "frozen_worker_headless_loopback",
                      "cases": counts, "elapsed_seconds": round(time.monotonic() - started, 3),
                      "per_worker_seconds_median": round(statistics.median(durations), 3)}, ensure_ascii=False))

if __name__ == "__main__":
    main()
