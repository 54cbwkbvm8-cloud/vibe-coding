"""Local synthetic Chat Completions server. No proxy or upstream requests."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Event, Thread


ANSWER = "奶蛙 🐸\n\n```python\nprint(2 + 3)\n```\n\n$x^2$"


def chunk(text):
    return ("data: " + json.dumps({"choices": [{"delta": {"content": text}}]},
                                   ensure_ascii=False) + "\r\n\r\n").encode()


@contextmanager
def synthetic_http(mode="answer"):
    records = []
    entered, release = Event(), Event()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_POST(self):
            if self.path != "/chat/completions":
                self.send_error(404)
                return
            self.server.requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            entered.set()
            try:
                if isinstance(mode, int):
                    self.send_response(mode)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b'{"error":{"message":"synthetic detail"}}')
                    return
                if mode == "redirect":
                    self.send_response(307)
                    self.send_header("Location", "/should-not-receive-key")
                    self.end_headers()
                    return
                if mode == "first_wait":
                    release.wait(4)
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.end_headers()
                if mode == "malformed":
                    self.wfile.write(b"data: {bad}\n\n")
                    return
                if mode == "utf8":
                    self.wfile.write(b"data: \xff\n\n")
                    return
                if mode == "too_long":
                    self.wfile.write(b"data: " + b"x" * 150_000 + b"\n\n")
                    return
                data = b": keep-alive\r\n\r\n" + chunk("") + chunk(ANSWER[:6])
                for byte in data:
                    self.wfile.write(bytes([byte]))
                self.wfile.flush()
                if mode == "between_chunks":
                    release.wait(4)
                if mode == "disconnect":
                    return
                self.wfile.write(chunk(ANSWER[6:]) + b"data: [DONE]\n\n")
                if mode == "duplicate_done":
                    self.wfile.write(b"data: [DONE]\n\n" + chunk("ignored"))
            except OSError:
                pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.requests = records
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": .025}, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}", records, entered
        finally:
            release.set()
            server.shutdown()
            thread.join(2)
