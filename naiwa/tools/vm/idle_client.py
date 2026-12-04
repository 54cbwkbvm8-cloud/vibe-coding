"""Hold an idle bridge connection: handshake, ping every 5s, then close."""

from __future__ import annotations

import argparse
import sys
import time


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--token", default=None)
    parser.add_argument("--seconds", type=float, default=50)
    parser.add_argument("--connect-timeout", type=float, default=30)
    parser.add_argument("--src", default=r"C:\Users\LOCAL_USER\work\merged\app\src")
    args = parser.parse_args()

    sys.path.insert(0, args.src)
    from ai_quiz_overlay.services.pet_bridge.client import PetBridgeClient

    started = time.monotonic()
    deadline = started + args.connect_timeout
    client = PetBridgeClient(expected_pid=args.pid)
    while True:
        try:
            client.connect(timeout_ms=1000)
            break
        except OSError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.5)
    print(f"CONNECTED after {time.monotonic() - started:.1f}s server_pid={client.server_pid}", flush=True)
    try:
        ack = client.handshake(token=args.token)
        print(f"HELLO ok={ack.get('ok')} trusted={ack.get('payload', {}).get('trusted')}", flush=True)
        pings = 0
        end = time.monotonic() + args.seconds
        while time.monotonic() < end:
            client.call("ping", {})
            pings += 1
            time.sleep(5)
        print(f"PINGS {pings}", flush=True)
    finally:
        client.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())