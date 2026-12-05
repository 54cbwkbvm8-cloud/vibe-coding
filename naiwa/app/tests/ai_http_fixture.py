"""Local synthetic Chat Completions server. No proxy or upstream requests."""
from contextlib import contextmanager, nullcontext
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Event, Thread
from unittest.mock import patch
import time
import logging


ANSWER = "奶蛙 🐸\n\n```python\nprint(2 + 3)\n```\n\n$x^2$"


def chunk(text):
    return ("data: " + json.dumps({"choices": [{"delta": {"content": text}}]},
                                   ensure_ascii=False) + "\r\n\r\n").encode()


@contextmanager
def synthetic_http(mode="answer", *, isolate_profile=True):
    records = []
    entered, release = Event(), Event()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_POST(self):
            if self.path != "/chat/completions":
                self.send_error(404)
                return
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.server.requests.append(payload)
            scenario = mode(payload) if callable(mode) else mode
            entered.set()
            try:
                if isinstance(scenario, int):
                    self.send_response(scenario)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b'{"error":{"message":"synthetic detail"}}')
                    return
                if scenario == "redirect":
                    self.send_response(307)
                    self.send_header("Location", "/should-not-receive-key")
                    self.end_headers()
                    return
                if scenario == "first_wait":
                    release.wait(4)
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.end_headers()
                if scenario in ("native", "native_preview"):
                    self.wfile.write(chunk("### 奶蛙合成流式验收 🐸\n\n"))
                    self.wfile.flush()
                    time.sleep(.68 if scenario == "native_preview" else .18)
                    if scenario == "native_preview":
                        self.wfile.write(chunk("这是用于预览的合成数据。\n\n| 概念 | 要点 |\n| --- | --- |\n| 进程 | 地址空间独立 |\n| 线程 | 共享进程资源 |\n\n"))
                        self.wfile.flush()
                        time.sleep(.28)
                        self.wfile.write(chunk("$$\n\\frac{T}{n}\n$$\n\n```python\nprint(sum([2, 3]))\n```\n\n"))
                        self.wfile.flush()
                        time.sleep(.28)
                    self.wfile.write(chunk("正式 Provider 已接收网络回复。") + b"data: [DONE]\n\n")
                    return
                if scenario == "empty":
                    self.wfile.write(b"data: [DONE]\n\n")
                    return
                if scenario == "malformed":
                    self.wfile.write(b"data: {bad}\n\n")
                    return
                if scenario == "utf8":
                    self.wfile.write(b"data: \xff\n\n")
                    return
                if scenario == "too_long":
                    self.wfile.write(b"data: " + b"x" * 150_000 + b"\n\n")
                    return
                data = b": keep-alive\r\n\r\n" + chunk("") + chunk(ANSWER[:6])
                for byte in data:
                    self.wfile.write(bytes([byte]))
                self.wfile.flush()
                if scenario == "between_chunks":
                    release.wait(4)
                if scenario == "disconnect":
                    return
                self.wfile.write(chunk(ANSWER[6:]) + b"data: [DONE]\n\n")
                if scenario == "duplicate_done":
                    self.wfile.write(b"data: [DONE]\n\n" + chunk("ignored"))
            except OSError:
                pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.requests = records
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": .025}, daemon=True)
        thread.start()
        try:
            logger = logging.getLogger("ai_quiz_overlay")
            environment = patch.object(logger, "handlers", [logging.NullHandler()]) if isolate_profile else nullcontext()
            with environment:
                yield f"http://127.0.0.1:{server.server_port}", records, entered
        finally:
            release.set()
            server.shutdown()
            thread.join(2)
