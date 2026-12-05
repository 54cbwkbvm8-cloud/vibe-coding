"""Qt signal adapter for the headless chat execution core."""

from PySide6.QtCore import QObject, Signal, Slot

from .chat_provider import ChatProvider, ChatRequest
from .provider_execution import ProviderExecution


class ProviderChatWorker(QObject):
    chunk_ready = Signal(str)
    completed = Signal(str)
    cancelled = Signal(str)
    failed = Signal(str)

    def __init__(self, provider: ChatProvider, request: ChatRequest) -> None:
        super().__init__()
        self._execution = ProviderExecution(provider, request)

    @Slot()
    def run(self) -> None:
        end = self._execution.run(self.chunk_ready.emit)
        if end is None:
            return
        if end.status == "completed":
            self.completed.emit(end.answer)
        elif end.status == "cancelled":
            self.cancelled.emit(end.answer)
        else:
            self.failed.emit(end.message)

    def request_stop(self) -> None:
        self._execution.stop()
