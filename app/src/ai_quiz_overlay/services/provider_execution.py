"""One provider request, shared by adapters with different dispatch mechanisms."""

from collections.abc import Callable
from dataclasses import dataclass
from threading import Event, Lock
from typing import Literal

from ..logging_config import log_event
from .chat_provider import ChatProvider, ChatRequest, ChatStream, ProviderCancelledError, ProviderRequestError

Status = Literal["completed", "cancelled", "failed", "timed_out"]
TIMEOUT_CODES = {"connect_timeout", "read_timeout"}


@dataclass(frozen=True)
class Terminal:
    status: Status
    answer: str
    code: str | None = None
    message: str = ""


class ProviderExecution:
    def __init__(self, provider: ChatProvider, request: ChatRequest) -> None:
        self._provider = provider
        self._request: ChatRequest | None = request
        self._stop = Event()
        self._lock = Lock()
        self._stream: ChatStream | None = None
        self._finished = False

    def stop(self) -> None:
        with self._lock:
            if self._finished or self._stop.is_set():
                return
            self._stop.set()
            stream = self._stream
        if stream is not None:
            stream.close()

    def run(self, on_chunk: Callable[[str], None]) -> Terminal | None:
        with self._lock:
            request = self._request
            self._request = None
        if request is None:
            return None

        parts: list[str] = []
        log_event("api_request_started")
        try:
            if self._stop.is_set():
                raise ProviderCancelledError()
            stream = self._provider.open_stream(request)
            del request
            with self._lock:
                self._stream = stream
            try:
                if self._stop.is_set():
                    raise ProviderCancelledError()
                for text in stream:
                    if self._stop.is_set():
                        raise ProviderCancelledError()
                    if text:
                        parts.append(text)
                        on_chunk(text)
            finally:
                with self._lock:
                    self._stream = None
                stream.close()
            status: Status = "completed"
            code, message = None, ""
        except ProviderCancelledError:
            status, code, message = "cancelled", None, ""
        except ProviderRequestError as exc:
            status = "timed_out" if exc.code in TIMEOUT_CODES else "failed"
            code, message = exc.code, str(exc)
        except Exception as exc:
            log_event("api_unexpected_error", error_type=type(exc).__name__)
            status, code, message = "failed", "internal_error", "请求过程中发生错误，请检查网络或配置。"

        with self._lock:
            if self._stop.is_set():
                status, code, message = "cancelled", None, ""
            self._finished = True
        if status in ("completed", "cancelled"):
            log_event(f"api_request_{status}")
        return Terminal(status, "".join(parts), code, message)
