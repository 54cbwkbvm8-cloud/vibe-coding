"""Headless behavior of the original Provider over a real local HTTP socket."""
from dataclasses import replace
import unittest

from ai_http_fixture import ANSWER, synthetic_http
from ai_quiz_overlay.config import AppConfig
from ai_quiz_overlay.services.chat_provider import (
    ChatRequest, ProviderCancelledError, ProviderRequestError,
)
from ai_quiz_overlay.services.chat_session import ASSISTANT_SYSTEM_PROMPT, ChatSession
from ai_quiz_overlay.services.provider_registry import create_chat_provider


def request(url, messages=None, timeout=1):
    return ChatRequest(replace(AppConfig(), base_url=url, timeout_seconds=timeout),
                       "synthetic-key", messages or [{"role": "user", "content": "合成 🐸"}])


class ProviderContract(unittest.TestCase):
    def stream(self, url, messages=None):
        return create_chat_provider("api").open_stream(request(url, messages))

    def test_local_transport_unicode_markdown_and_multi_turn(self):
        session = ChatSession(ASSISTANT_SYSTEM_PROMPT)
        with synthetic_http() as (url, calls, _):
            messages = session.begin_turn("第一问")
            stream = self.stream(url, messages)
            self.assertEqual("".join(stream), ANSWER)
            session.complete_turn(ANSWER)
            followup = session.begin_turn("追问")
            self.assertEqual("".join(self.stream(url, followup)), ANSWER)
            self.assertEqual([m["role"] for m in calls[1]["messages"]],
                             ["system", "user", "assistant", "user"])
            self.assertEqual(calls[1]["messages"][2]["content"], ANSWER)
            self.assertTrue(calls[0]["stream"])
            self.assertEqual(calls[0]["thinking"], {"type": "disabled"})

    def test_stop_before_send_and_partial_stream(self):
        with synthetic_http("between_chunks") as (url, calls, _):
            unopened = self.stream(url)
            unopened.close()
            with self.assertRaises(ProviderCancelledError):
                list(unopened)
            self.assertFalse(calls)
            stream = self.stream(url)
            cursor = iter(stream)
            self.assertEqual(next(cursor), ANSWER[:6])
            stream.close()
            with self.assertRaises(ProviderCancelledError):
                next(cursor)

    def test_errors_and_no_redirect(self):
        cases = {401: "认证", 402: "余额不足", 403: "无权", 404: "不存在",
                 422: "参数", 429: "限流", 500: "服务端", 503: "繁忙",
                 "redirect": "307", "malformed": "流式数据", "first_wait": "超时"}
        for mode, message in cases.items():
            with self.subTest(mode=mode), synthetic_http(mode) as (url, calls, _):
                with self.assertRaisesRegex(ProviderRequestError, message):
                    list(self.stream(url))
                self.assertEqual(len(calls), 1)

    def test_truncated_oversized_and_invalid_utf8_streams_fail(self):
        for mode in ("disconnect", "too_long", "utf8"):
            with self.subTest(mode=mode), synthetic_http(mode) as (url, _, _):
                with self.assertRaises(ProviderRequestError):
                    list(self.stream(url))

    def test_finish_ignores_duplicate_provider_end(self):
        with synthetic_http("duplicate_done") as (url, _, _):
            self.assertEqual("".join(self.stream(url)), ANSWER)
