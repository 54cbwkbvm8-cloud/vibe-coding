"""Manual bridge probe: connect, verify identity, handshake and ping.

Examples:
    python tools/bridge_demo.py --exe "C:\\path\\to\\奶蛙桌宠.exe"
    python tools/bridge_demo.py --pid 1234 --loop
    python tools/bridge_demo.py --exe ... --send quit
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app" / "src"))

from ai_quiz_overlay.services.pet_bridge.client import (  # noqa: E402
    BridgeIdentityError,
    PetBridgeClient,
)
from ai_quiz_overlay.services.pet_bridge.protocol import ProtocolError  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--pid", type=int, help="expected pet process id")
    target.add_argument("--exe", help="expected pet executable path")
    parser.add_argument("--pipe", default=None, help="override pipe name (tests only)")
    parser.add_argument("--loop", action="store_true", help="ping every 5 seconds")
    parser.add_argument("--watch", action="store_true", help="reconnect forever")
    parser.add_argument("--events", action="store_true", help="subscribe and print events")
    parser.add_argument("--retry-delay", type=float, default=1.0)
    parser.add_argument("--send", default=None, help="send one command after ping")
    parser.add_argument("--token", default=None, help="one-time bridge token")
    parser.add_argument("--state", default=None, help="set AI state before listening")
    args = parser.parse_args()

    while True:
        code = run_session(args)
        if not args.watch:
            return code
        print("RECONNECTING")
        time.sleep(max(0.2, args.retry_delay))


def run_session(args: argparse.Namespace) -> int:
    client = PetBridgeClient(
        expected_pid=args.pid,
        expected_exe=args.exe,
        path=args.pipe,
    )
    try:
        client.connect()
    except BridgeIdentityError as exc:
        print(f"IDENTITY_REJECTED {exc.code}")
        return 2
    except OSError as exc:
        print(f"CONNECT_FAILED {exc}")
        return 3

    print(f"server_pid={client.server_pid}")
    try:
        ack = client.handshake(token=args.token)
        print(f"hello_ack={ack.get('payload')}")
        if args.state:
            print("state", client.call("state.set", {"state": args.state}))
        if args.events:
            client.call(
                "event.subscribe",
                {
                    "events": [
                        "pet.clicked",
                        "pet.double_clicked",
                        "pet.drag_started",
                        "pet.drag_ended",
                        "pet.visibility",
                        "pet.fullscreen",
                        "pet.crowd",
                        "pet.hunger",
                        "pet.sleeping",
                        "pet.menu",
                    ]
                },
            )
            print("subscribed")
            while True:
                message = client.receive(60000)
                if message.get("kind") == "evt":
                    print("EVENT", message.get("name"), message.get("payload"))
        while True:
            client.call("ping", {})
            print("pong")
            if args.send:
                response = client.call(args.send, {})
                print(f"sent={args.send} response={response}")
                args.send = None
            if not args.loop:
                break
            time.sleep(5)
    except ProtocolError as exc:
        print(f"PROTOCOL_ERROR {exc.code}")
        return 4
    except (OSError, TimeoutError) as exc:
        print(f"DISCONNECTED {exc}")
        return 5
    finally:
        client.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())