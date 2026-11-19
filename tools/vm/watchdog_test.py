"""Capture-hide watchdog probe: timeout, disconnect and default-timeout modes."""

from __future__ import annotations

import argparse
import json
import sys
import time


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--token", default=None)
    parser.add_argument("--mode", choices=["timeout", "disconnect", "default"], required=True)
    parser.add_argument("--wait-ms", type=int, default=12000)
    parser.add_argument("--src", default=r"C:\Users\LOCAL_USER\work\merged\app\src")
    args = parser.parse_args()
    sys.path.insert(0, args.src)
    from ai_quiz_overlay.services.pet_bridge.client import PetBridgeClient

    result = {"mode": args.mode}
    deadline = time.monotonic() + 30
    client = PetBridgeClient(expected_pid=args.pid)
    while True:
        try:
            client.connect(timeout_ms=1000)
            break
        except OSError:
            if time.monotonic() >= deadline:
                result["error"] = "connect_timeout"
                print(json.dumps(result), flush=True)
                return 2
            time.sleep(0.5)
    try:
        client.handshake(token=args.token)
        ack = client.call("capture.hide", {})
        result["ack_ok"] = bool(ack.get("ok"))
        if args.mode == "disconnect":
            client.close()
            result["closed"] = True
            print(json.dumps(result), flush=True)
            return 0
        started = time.monotonic()
        event = None
        while (time.monotonic() - started) * 1000 < args.wait_ms:
            try:
                message = client.receive(1000)
            except TimeoutError:
                continue
            if message.get("kind") == "evt" and message.get("name") == "pet.error":
                event = message.get("payload", {})
                break
        result["elapsed_ms"] = round((time.monotonic() - started) * 1000)
        result["event"] = event
        result["got_event"] = event is not None
        print(json.dumps(result), flush=True)
        return 0 if event is not None else 3
    except Exception as exc:  # report the type only, never message content
        result["error"] = type(exc).__name__
        print(json.dumps(result), flush=True)
        return 4
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())