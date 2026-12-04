"""Stream fake bubble blocks into the pet to stress text layout and fonts."""

from __future__ import annotations

import argparse
import sys
import time


def make_blocks(n: int):
    return [
        {"type": "p", "text": f"流式测试第 {n} 段：这一段用于测量字体缓存与 GDI 句柄，内容全部是假数据。"},
        {"type": "h", "text": f"小标题 {n}"},
        {"type": "code", "runs": [{"text": f"value = {n} * 2;", "code": True}]},
        {"type": "list", "text": f"列表项 {n}"},
        {"type": "quote", "text": f"引用内容 {n}"},
    ]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--token", default=None)
    parser.add_argument("--seconds", type=float, default=110)
    parser.add_argument("--interval", type=float, default=0.25)
    parser.add_argument("--reset-every", type=float, default=30)
    parser.add_argument("--src", default=r"C:\Users\LOCAL_USER\work\merged\app\src")
    args = parser.parse_args()

    sys.path.insert(0, args.src)
    from ai_quiz_overlay.services.pet_bridge.client import PetBridgeClient

    started = time.monotonic()
    deadline = started + 30
    client = PetBridgeClient(expected_pid=args.pid)
    while True:
        try:
            client.connect(timeout_ms=1000)
            break
        except OSError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.5)
    client.handshake(token=args.token)
    print(f"CONNECTED after {time.monotonic() - started:.1f}s", flush=True)

    end = time.monotonic() + args.seconds
    last_reset = time.monotonic()
    appends = 0
    resets = 0
    n = 0
    try:
        client.call("bubble.show", {"blocks": make_blocks(0), "theme": "light"})
        while time.monotonic() < end:
            n += 1
            client.call("bubble.append", {"blocks": make_blocks(n)})
            appends += 1
            if time.monotonic() - last_reset >= args.reset_every:
                client.call("bubble.hide", {})
                client.call("bubble.show", {"blocks": make_blocks(n), "theme": "light"})
                resets += 1
                last_reset = time.monotonic()
            time.sleep(args.interval)
        client.call("bubble.hide", {})
        print(f"APPENDS {appends} RESETS {resets}", flush=True)
    finally:
        client.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())