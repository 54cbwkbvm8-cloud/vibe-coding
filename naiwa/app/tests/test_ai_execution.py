"""Terminal and cancellation contract shared by the Qt and Sidecar adapters."""
from threading import Event, Thread
import unittest

from ai_http_fixture import ANSWER, synthetic_http
from ai_quiz_overlay.services.provider_execution import ProviderExecution
from ai_quiz_overlay.services.provider_registry import create_chat_provider
from test_ai_provider_contract import request


class ExecutionContract(unittest.TestCase):
    def test_success_has_one_terminal_and_releases_the_credential(self):
        with synthetic_http() as (url, _, _):
            execution = ProviderExecution(create_chat_provider("api"), request(url))
            chunks = []
            end = execution.run(chunks.append)
            self.assertEqual((end.status, end.answer), ("completed", ANSWER))
            self.assertEqual("".join(chunks), ANSWER)
            self.assertIsNone(execution.run(chunks.append))

    def test_cancel_after_first_fragment_preserves_partial_and_stops_second(self):
        with synthetic_http("between_chunks") as (url, _, _):
            execution = ProviderExecution(create_chat_provider("api"), request(url))
            terminal = []
            chunks = []
            first = Event()

            def on_chunk(text):
                chunks.append(text)
                first.set()

            thread = Thread(target=lambda: terminal.append(execution.run(on_chunk)))
            thread.start()
            try:
                self.assertTrue(first.wait(3))
                execution.stop()
                execution.stop()
                thread.join(2)
                self.assertFalse(thread.is_alive())
                self.assertEqual(chunks, [ANSWER[:6]])
                self.assertEqual((terminal[0].status, terminal[0].answer), ("cancelled", ANSWER[:6]))
            finally:
                thread.join(6)

    def test_timeout_and_authentication_have_distinct_terminal_codes(self):
        for mode, expected in (("first_wait", ("timed_out", "read_timeout")),
                               (401, ("failed", "api_key_invalid"))):
            with self.subTest(mode=mode), synthetic_http(mode) as (url, _, _):
                execution = ProviderExecution(create_chat_provider("api"), request(url))
                end = execution.run(lambda _text: self.fail("unexpected chunk"))
                self.assertEqual((end.status, end.code), expected)
