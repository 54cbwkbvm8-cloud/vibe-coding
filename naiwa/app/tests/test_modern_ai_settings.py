"""Modern AI settings through the one-shot protocol with synthetic state only."""

from contextlib import contextmanager
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

import httpx

from ai_quiz_overlay.config import AppConfig
from ai_quiz_overlay.credentials import CredentialError, delete_api_key, load_api_key, save_api_key
from ai_quiz_overlay.services.ai_service import AIService
from ai_quiz_overlay.services.chat_session import SYSTEM_PROMPT
from test_ai_service import ROOT, pack, receive


DEFAULTS = {"schema_version": 1, "model": "deepseek-flash", "mode": "quiz",
            "timeout_seconds": 60, "system_prompt": None}
OFFICIAL = "https://api.deepseek.com"
FAKE_KEY = "synthetic-credential-0000"


class ModernSettingsContract(unittest.TestCase):
    def setUp(self):
        root = TemporaryDirectory(prefix="naiwa-modern-ai-")
        self.addCleanup(root.cleanup)
        self.profile = Path(root.name)
        self.config_dir = self.profile / "AIQuizOverlay"
        self.config_dir.mkdir()
        self.legacy_path = self.config_dir / "config.json"
        self.settings_path = self.config_dir / "modern-ai-settings.json"
        self.key_path = self.config_dir / "api_key.bin"

    def production(self, kind, **fields):
        child = subprocess.run(
            [sys.executable, ROOT / "desktop/naiwa/sidecars/python_ai.py"],
            env={**os.environ, "APPDATA": str(self.profile), "LOCALAPPDATA": str(self.profile)},
            input=pack({"v": 2, "kind": kind, "id": 5, **fields}), capture_output=True,
            timeout=5, check=False,
        )
        self.assertEqual((child.returncode, child.stderr), (0, b""))
        return self.response(child.stdout)

    def wire(self, service, kind, **fields):
        sink = BytesIO()
        result = service.serve(BytesIO(pack({"v": 2, "kind": kind, "id": 5, **fields})), sink)
        self.assertEqual(result, 0)
        return self.response(sink.getvalue())

    def response(self, output):
        source = BytesIO(output)
        self.assertEqual(receive(source), {"v": 2, "kind": "hello"})
        frame = receive(source)
        self.assertEqual(frame["id"], 5)
        self.assertIsNone(receive(source))
        return frame

    def service(self, read_key=lambda: FAKE_KEY, write_key=None, delete_key=None):
        from ai_quiz_overlay.services.modern_ai_settings import ModernAISettingsStore

        return AIService(AppConfig, read_key, self.key_path.is_file, write_key,
                         settings=ModernAISettingsStore(self.settings_path, self.legacy_path),
                         delete_key=delete_key)

    def assert_settings(self, response, source, settings=DEFAULTS, credential="missing"):
        self.assertEqual(response, {"v": 2, "kind": "settings", "id": 5, "data": {
            **settings, "source": source, "provider": "deepseek", "origin": OFFICIAL,
            "credential": credential,
        }})

    def test_read_import_and_reset_preserve_legacy_file_and_credential(self):
        self.assert_settings(self.production("settings_get"), "defaults")
        self.assertEqual(list(self.config_dir.iterdir()), [])
        old = {
            "schema_version": 1, "model": "deepseek-v4-pro", "work_mode": "global_assistant",
            "timeout_seconds": 18, "future_field": {"content": "synthetic unknown"},
        }
        legacy = json.dumps(old).encode()
        self.legacy_path.write_bytes(legacy)
        inherited = {**DEFAULTS, "model": "deepseek-v4-pro", "mode": "global_assistant",
                     "timeout_seconds": 18}
        self.key_path.write_bytes(b"synthetic encrypted data which cannot be read by DPAPI")
        self.assert_settings(self.production("settings_get"), "legacy", inherited, "configured")
        self.assertFalse(self.settings_path.exists())
        prompt = "  合成指令，原样保留。\n另一行  "
        edited = {**inherited, "system_prompt": prompt}
        self.assert_settings(self.production("settings_update", settings=edited), "saved", edited, "configured")
        self.assert_settings(self.production("settings_get"), "saved", edited, "configured")
        self.assertNotIn("system_prompt", self.production("health")["data"])
        self.assert_settings(self.production("settings_reset"), "saved", credential="configured")
        self.assertEqual(self.legacy_path.read_bytes(), legacy)
        self.assertTrue(self.key_path.exists())

    def test_legacy_unapproved_origin_is_inactive_until_user_saves_safe_settings(self):
        legacy = b'{"base_url":"https://unapproved.invalid/","work_mode":"global_assistant"}'
        self.legacy_path.write_bytes(legacy)
        self.key_path.write_bytes(b"synthetic opaque bytes")
        self.assert_settings(self.production("settings_get"), "legacy_invalid", credential="configured")
        self.assertEqual(self.production("health")["code"], "config_error")
        self.assertEqual(self.production("test_connection")["code"], "config_error")
        self.assert_settings(self.production("settings_reset"), "saved", credential="configured")
        self.assertEqual(self.legacy_path.read_bytes(), legacy)

    def test_invalid_settings_and_failed_atomic_replacement_preserve_previous_bytes(self):
        service = self.service()
        self.assert_settings(self.wire(service, "settings_update", settings=DEFAULTS), "saved")
        before = self.settings_path.read_bytes()
        for invalid in (
            {"origin": "https://unapproved.invalid"}, {"provider": "unknown"}, {"schema_version": True},
            {"model": "contains whitespace"}, {"mode": "other"}, {"timeout_seconds": True},
            {"timeout_seconds": 301}, {"system_prompt": "蛙" * 1366}, {"system_prompt": "\0"},
            {"system_prompt": "   "},
        ):
            with self.subTest(invalid=invalid):
                rejected = self.wire(service, "settings_update", settings={**DEFAULTS, **invalid})
                self.assertEqual((rejected["kind"], rejected["code"]), ("rejected", "bad_input"))
                self.assertEqual(self.settings_path.read_bytes(), before)
        with patch("ai_quiz_overlay.services.modern_ai_settings.os.replace", side_effect=OSError):
            failure = self.wire(service, "settings_update", settings={**DEFAULTS, "timeout_seconds": 14})
        self.assertEqual(failure["code"], "config_error")
        self.assertEqual(self.settings_path.read_bytes(), before)
        self.assertEqual(list(self.config_dir.iterdir()), [self.settings_path])

    def test_unknown_persisted_provider_or_version_cannot_read_credential(self):
        def forbidden():
            self.fail("an invalid profile must stop the credential read")

        service = self.service(read_key=forbidden)
        for override in ({"origin": "https://unapproved.invalid"}, {"schema_version": 2}):
            with self.subTest(override=override):
                document = {**DEFAULTS, "provider": "deepseek", "origin": OFFICIAL, **override}
                before = json.dumps(document).encode()
                self.settings_path.write_bytes(before)
                self.assertEqual(self.wire(service, "test_connection")["code"], "config_error")
                self.assertEqual(self.wire(service, "settings_get")["code"], "config_error")
                self.assertEqual(self.wire(service, "settings_reset")["code"], "config_error")
                self.assertEqual(self.settings_path.read_bytes(), before)

    def test_key_replace_delete_and_failed_encrypt_keep_expected_state(self):
        service = self.service(
            read_key=lambda: load_api_key(self.key_path),
            write_key=lambda key: save_api_key(key, self.key_path),
            delete_key=lambda: delete_api_key(self.key_path),
        )
        with patch("ai_quiz_overlay.credentials.protect_bytes", side_effect=lambda data: b"fake:" + data[::-1]), \
                patch("ai_quiz_overlay.credentials.unprotect_bytes", side_effect=lambda data: data[5:][::-1]):
            self.assertEqual(self.wire(service, "save_key", key=FAKE_KEY)["kind"], "saved")
            encrypted = self.key_path.read_bytes()
            self.assertNotIn(FAKE_KEY.encode(), encrypted)
            with patch("ai_quiz_overlay.credentials.protect_bytes", side_effect=CredentialError("synthetic")):
                self.assertEqual(self.wire(service, "save_key", key="synthetic-replacement")["code"],
                                 "credential_error")
            self.assertEqual(self.key_path.read_bytes(), encrypted)
            with patch("ai_quiz_overlay.credentials.os.replace", side_effect=OSError):
                self.assertEqual(self.wire(service, "save_key", key="synthetic-replacement")["code"],
                                 "credential_error")
            self.assertEqual(self.key_path.read_bytes(), encrypted)
            self.assertEqual(list(self.config_dir.iterdir()), [self.key_path])
            self.assertEqual(self.wire(service, "save_key", key="synthetic-replacement")["kind"], "saved")
            self.assertEqual(load_api_key(self.key_path), "synthetic-replacement")
            for _ in range(2):
                self.assertEqual(self.wire(service, "delete_key")["kind"], "deleted")
            self.assertFalse(self.key_path.exists())
            self.assert_settings(self.wire(service, "settings_get"), "defaults")

    @contextmanager
    def provider_transport(self, handler):
        client = httpx.Client

        def mocked_client(**options):
            self.assertFalse(options["follow_redirects"])
            self.assertFalse(options["trust_env"])
            return client(**options, transport=httpx.MockTransport(handler))

        with patch("ai_quiz_overlay.services.deepseek_provider.httpx.Client", side_effect=mocked_client), \
                patch("ai_quiz_overlay.logging_config.get_logger"):
            yield

    def test_connection_uses_official_provider_and_synthetic_prompt_only(self):
        service = self.service()
        self.wire(service, "settings_update", settings={**DEFAULTS, "system_prompt": "synthetic private preference"})
        calls = []

        def handle(request):
            self.assertEqual(str(request.url), OFFICIAL + "/chat/completions")
            self.assertEqual(request.headers["Authorization"], f"Bearer {FAKE_KEY}")
            calls.append(json.loads(request.content))
            if len(calls) == 1:
                return httpx.Response(302, headers={"Location": "https://unapproved.invalid"})
            return httpx.Response(200, text='data: {"choices":[{"delta":{"content":"synthetic secret answer"}}]}\n\ndata: [DONE]\n\n')

        with self.provider_transport(handle):
            self.assertEqual(self.wire(service, "test_connection")["code"], "provider_error")
            self.assertEqual(len(calls), 1)
            self.assertEqual(self.wire(service, "test_connection"), {"v": 2, "kind": "connection_tested", "id": 5})
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0], calls[1])
        self.assertEqual(calls[0]["model"], DEFAULTS["model"])
        self.assertEqual(calls[0]["max_tokens"], 1)
        self.assertEqual(calls[0]["messages"], [{"role": "user", "content": "Reply with OK."}])

    def test_chat_uses_saved_system_text_and_reset_restores_mode_default(self):
        service = self.service()
        calls = []
        prompt = "  测试用的完整系统提示。\n保留换行。  "

        def handle(request):
            calls.append(json.loads(request.content))
            completion = 'data: {"choices":[{"delta":{"content":"合成文本"}}]}\n\ndata: [DONE]\n\n'
            return httpx.Response(200, text=completion)

        def chat():
            command = pack({"v": 2, "id": 5, "kind": "start", "session": 7, "text": "合成问题", "history": []})
            read_finished = Event()

            class LiveInput(BytesIO):
                def read(self, size=-1):
                    if self.tell() == len(command):
                        read_finished.wait(3)
                    return super().read(size)

            output = BytesIO()
            try:
                self.assertEqual(service.serve(LiveInput(command), output), 0)
            finally:
                read_finished.set()
            messages = BytesIO(output.getvalue())
            self.assertEqual([receive(messages)["kind"] for _ in range(4)],
                             ["hello", "accepted", "chunk", "completed"])

        with self.provider_transport(handle):
            self.wire(service, "settings_update", settings={**DEFAULTS, "system_prompt": prompt})
            chat()
            self.wire(service, "settings_reset")
            chat()
        for sent, leading in zip(calls, (prompt, SYSTEM_PROMPT), strict=True):
            self.assertNotIn("max_tokens", sent)
            self.assertTrue(sent["messages"][0]["content"].startswith(leading))
            self.assertIn("奶蛙风格", sent["messages"][0]["content"])
            self.assertEqual(sent["messages"][1], {"role": "user", "content": "合成问题"})


if __name__ == "__main__":
    unittest.main()
