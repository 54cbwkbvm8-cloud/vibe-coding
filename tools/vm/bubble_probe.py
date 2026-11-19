"""Step-by-step bridge probe for bubble commands."""

from __future__ import annotations

import argparse
import sys
import time


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--token", default=None)
    parser.add_argument("--src", default=r"C:\Users\LOCAL_USER\work\merged\app\src")
    args = parser.parse_args()
    sys.path.insert(0, args.src)
    from ai_quiz_overlay.services.pet_bridge.client import PetBridgeClient

    client = PetBridgeClient(expected_pid=args.pid)
    deadline = time.monotonic() + 20
    while True:
        try:
            client.connect(timeout_ms=1000)
            break
        except OSError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.5)
    print("CONNECTED", flush=True)
    print("HELLO", client.handshake(token=args.token).get("ok"), flush=True)
    steps = [
        ("ping", {}),
        ("bubble.show", {"blocks": [{"type": "p", "text": "第一段假数据"}], "theme": "light"}),
    ]
    for name, payload in steps:
        print(name, client.call(name, payload), flush=True)
        time.sleep(0.5)
    for i in range(3):
        print("ping", client.call("ping", {}), flush=True)
        print("bubble.append", client.call("bubble.append", {"blocks": [
            {"type": "p", "text": f"追加 {i}"},
            {"type": "h", "text": f"标题 {i}"},
            {"type": "code", "runs": [{"text": f"x = {i};", "code": True}]},
        ]}), flush=True)
        time.sleep(0.5)
    print("bubble.hide", client.call("bubble.hide", {}), flush=True)
    client.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())