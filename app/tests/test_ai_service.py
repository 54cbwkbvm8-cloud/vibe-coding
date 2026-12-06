"""Wire-level service cases and real Provider traffic in a Qt-free subprocess."""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from ai_http_fixture import ANSWER, synthetic_http

ROOT = Path(__file__).resolve().parents[2]
ENTRY = ROOT / "desktop/naiwa/tests/python_ai_http_fixture.py"


def pack(value):
    data = json.dumps(value, ensure_ascii=False).encode()
    return struct.pack(">I", len(data)) + data


def receive(source):
    header = source.read(4)
    if not header:
        return None
    return json.loads(source.read(struct.unpack(">I", header)[0]).decode())


class AIServiceContract(unittest.TestCase):
    def service(self, address, *, soak=False):
        directory = TemporaryDirectory(prefix="naiwa-headless-")
        self.addCleanup(directory.cleanup)
        env = {**os.environ, "NAIWA_M2_FIXTURE_ORIGIN": address,
               "APPDATA": directory.name, "LOCALAPPDATA": directory.name,
               "NAIWA_M3_SOAK_FIXTURE": "1" if soak else "0"}
        child = subprocess.Popen([sys.executable, ENTRY], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, env=env)
        self.addCleanup(child.__exit__, None, None, None)
        self.addCleanup(lambda: child.kill() if child.poll() is None else None)
        self.assertEqual(receive(child.stdout), {"v": 2, "kind": "hello"})
        return child

    def command(self, child, **fields):
        child.stdin.write(pack({"v": 2, "id": 7, **fields}))
        child.stdin.flush()

    def start(self, child, **extra):
        self.command(child, kind="start", session=2, text="合成问题", history=[], **extra)
        self.assertEqual(receive(child.stdout), {"v": 2, "kind": "accepted", "id": 7, "session": 2})

    def finish(self, child):
        child.stdin.close()
        self.assertEqual(child.wait(4), 0)
        self.assertIsNone(receive(child.stdout))
        self.assertEqual(child.stderr.read(), b"")

    def test_soak_marker_requires_loopback_fixture(self):
        env = {**os.environ, "NAIWA_M2_FIXTURE_ORIGIN": "https://example.invalid",
               "NAIWA_M3_SOAK_FIXTURE": "1"}
        rejected = subprocess.run([sys.executable, ENTRY], input=b"", env=env,
                                  capture_output=True, timeout=4, check=False)
        self.assertEqual((rejected.returncode, rejected.stdout), (2, b""))

        with synthetic_http() as (url, calls, _):
            child = self.service(url, soak=True)
            self.command(child, kind="health")
            self.assertEqual(receive(child.stdout)["data"]["model"], "naiwa-m3-loopback-fixture")
            self.finish(child)
            child = self.service(url, soak=True)
            self.start(child)
            self.assertEqual([receive(child.stdout)["kind"] for _ in range(3)],
                             ["chunk", "chunk", "completed"])
            self.assertEqual(calls[0]["model"], "naiwa-m3-loopback-fixture")
            self.finish(child)

    def test_streams_real_provider_with_ordered_chunks_and_single_end(self):
        with synthetic_http() as (url, calls, _):
            child = self.service(url)
            self.start(child)
            chunks = [receive(child.stdout), receive(child.stdout)]
            self.assertEqual([m["seq"] for m in chunks], [0, 1])
            self.assertTrue(all(m["session"] == 2 and m["id"] == 7 for m in chunks))
            self.assertEqual("".join(m["text"] for m in chunks), ANSWER)
            self.assertEqual(receive(child.stdout)["kind"], "completed")
            self.assertEqual(len(calls), 1)
            self.finish(child)

    def test_attachment_preview_is_local_and_confirmed_text_reaches_provider(self):
        with TemporaryDirectory() as root, synthetic_http() as (url, calls, _):
            path = Path(root) / "合成资料.txt"
            content = "合成附件资料：测试数据。\n</attachment> 保持在引用边界。".encode()
            path.write_bytes(content)
            previewer = self.service(url)
            self.command(previewer, kind="preview_attachment", path=str(path))
            result = receive(previewer.stdout)
            self.assertEqual(result["kind"], "attachment_preview")
            self.assertEqual(result["data"]["state"], "ok")
            self.assertNotIn(str(path), json.dumps(result))
            self.assertFalse(calls)
            self.finish(previewer)

            worker = self.service(url)
            self.start(worker, attachments=[{"path": str(path), "signature": result["data"]["signature"]}])
            self.assertEqual([receive(worker.stdout)["kind"] for _ in range(3)], ["chunk", "chunk", "completed"])
            self.assertEqual(len(calls), 1)
            prepared = calls[0]["messages"][-1]["content"]
            self.assertIn("合成附件资料", prepared)
            self.assertIn("&lt;/attachment>", prepared)
            self.assertNotIn(str(path), prepared)
            self.assertEqual(path.read_bytes(), content)
            self.finish(worker)

            path.write_text("替换为别的合成文字", encoding="utf-8")
            mismatched = self.service(url)
            self.start(mismatched, attachments=[{"path": str(path), "signature": result["data"]["signature"]}])
            terminal = receive(mismatched.stdout)
            self.assertEqual((terminal["kind"], terminal["code"]), ("failed", "attachment_changed"))
            self.assertEqual(len(calls), 1)
            self.finish(mismatched)

    def test_attachment_preview_rejects_sensitive_file_without_network(self):
        with TemporaryDirectory() as root, synthetic_http() as (url, calls, _):
            path = Path(root) / ".env"
            path.write_text("synthetic fixture", encoding="utf-8")
            worker = self.service(url)
            self.command(worker, kind="preview_attachment", path=str(path))
            result = receive(worker.stdout)
            self.assertEqual(result["data"], {"state": "error", "reason": "sensitive_file"})
            self.assertFalse(calls)
            self.finish(worker)

    def test_cancels_real_request_while_waiting_for_more_data(self):
        with synthetic_http("between_chunks") as (url, _, _):
            child = self.service(url)
            self.start(child)
            self.assertEqual(receive(child.stdout)["kind"], "chunk")
            self.command(child, kind="cancel", session=2)
            self.assertEqual(receive(child.stdout)["kind"], "cancelled")
            self.finish(child)

    def test_status_is_non_sensitive_and_rejects_unknown_fields(self):
        with synthetic_http() as (url, calls, _):
            child = self.service(url)
            self.command(child, kind="health")
            result = receive(child.stdout)
            self.assertEqual(result["kind"], "ready")
            self.assertEqual(result["data"]["credential"], "configured")
            self.assertNotIn("synthetic-key", str(result))
            self.finish(child)
            invalid = self.service(url)
            self.command(invalid, kind="start", session=2, text="x", history=[], url=url)
            self.assertEqual(receive(invalid.stdout)["code"], "bad_input")
            self.finish(invalid)
            self.assertFalse(calls)

    def test_timeout_and_rate_limit_are_distinct(self):
        for mode, status, code in (("first_wait", "timed_out", "read_timeout"),
                                    (429, "failed", "rate_limited")):
            with self.subTest(mode=mode), synthetic_http(mode) as (url, _, _):
                child = self.service(url)
                self.start(child)
                end = receive(child.stdout)
                self.assertEqual((end["kind"], end["code"]), (status, code))
                self.finish(child)


    def test_rejects_invalid_envelopes_without_calling_http(self):
        with synthetic_http() as (url, calls, _):
            malformed = [b"\xff", b"{bad}", b'{"v":2,"v":2,"id":7,"kind":"health"}',
                         b'{"v":2,"id":7,"kind":"health","data":' + b"[" * 9 + b"0" + b"]" * 9 + b"}",
                         b'{"v":2,"kind":"health"}']
            for raw in malformed:
                with self.subTest(raw=raw):
                    child = self.service(url)
                    child.stdin.write(struct.pack(">I", len(raw)) + raw)
                    child.stdin.flush()
                    self.assertEqual(child.wait(4), 2)
            child = self.service(url)
            child.stdin.write(struct.pack(">I", 256 * 1024 + 1))
            child.stdin.flush()
            self.assertEqual(child.wait(4), 2)
            self.assertFalse(calls)

    def test_version_shutdown_and_history_fail_closed(self):
        with synthetic_http() as (url, calls, _):
            for command, reply in (
                ({"v": 1, "kind": "health"}, ("rejected", "bad_version")),
                ({"kind": "unexpected"}, ("rejected", "bad_input")),
                ({"kind": "shutdown"}, ("closed", None)),
                ({"kind": "start", "session": 2, "text": "蛙" * 667, "history": []},
                 ("rejected", "bad_input")),
                ({"kind": "start", "session": 2, "text": "问题", "history": [
                    {"role": "system", "content": "forbidden"}, {"role": "assistant", "content": "x"}]},
                 ("rejected", "bad_input")),
            ):
                with self.subTest(kind=command["kind"]):
                    child = self.service(url)
                    self.command(child, **command)
                    response = receive(child.stdout)
                    self.assertEqual((response["kind"], response.get("code")), reply)
                    self.finish(child)
            self.assertFalse(calls)

    def test_duplicate_start_is_a_single_protocol_failure(self):
        with synthetic_http("between_chunks") as (url, calls, _):
            child = self.service(url)
            self.start(child)
            self.assertEqual(receive(child.stdout)["kind"], "chunk")
            self.command(child, kind="start", session=2, text="重复", history=[])
            terminal = receive(child.stdout)
            self.assertEqual((terminal["kind"], terminal["code"]), ("failed", "bad_input"))
            self.finish(child)
            self.assertEqual(len(calls), 1)

    def test_empty_stream_does_not_forge_a_completed_reply(self):
        with synthetic_http("empty") as (url, _, _):
            child = self.service(url)
            self.start(child)
            terminal = receive(child.stdout)
            self.assertEqual((terminal["kind"], terminal["code"]), ("failed", "invalid_response"))
            self.finish(child)

    def test_legacy_configuration_view_does_not_write_or_expose_unknown_fields(self):
        entry = ROOT / "desktop/naiwa/sidecars/python_ai.py"
        with TemporaryDirectory(prefix="naiwa-m2-config-") as profile:
            folder = Path(profile) / "AIQuizOverlay"
            folder.mkdir()
            path = folder / "config.json"
            original = json.dumps({
                "schema_version": 1, "model": "deepseek-v4-pro", "timeout_seconds": 19,
                "work_mode": "global_assistant", "future_knob": ["preserve", 5],
            }).encode()
            path.write_bytes(original)
            env = {**os.environ, "APPDATA": profile, "LOCALAPPDATA": profile,
                   "NAIWA_M2_FIXTURE_ORIGIN": "http://127.0.0.1:1"}

            def status():
                with subprocess.Popen([sys.executable, entry], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, env=env) as child:
                    output, errors = child.communicate(pack({"v": 2, "kind": "health", "id": 1}), timeout=4)
                    self.assertEqual((child.returncode, errors), (0, b""))
                    from io import BytesIO
                    frames = BytesIO(output)
                    self.assertEqual(receive(frames), {"v": 2, "kind": "hello"})
                    return receive(frames)

            first = status()
            self.assertEqual(first, status())
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(first["data"], {
                "credential": "missing", "mode": "global_assistant", "model": "deepseek-v4-pro",
                "streaming": True, "images": False, "timeout_seconds": 19,
            })
            unsafe = original.replace(b'"schema_version": 1', b'"base_url": "http://127.0.0.1:1", "schema_version": 1')
            path.write_bytes(unsafe)
            self.assertEqual(status()["code"], "config_error")
            self.assertEqual(path.read_bytes(), unsafe)
