"""Export bubble renders to PNG using the --test-hooks bridge commands."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--token", default=None)
    parser.add_argument("--out", required=True)
    parser.add_argument("--src", default=r"C:\Users\LOCAL_USER\work\merged\app\src")
    args = parser.parse_args()
    sys.path.insert(0, args.src)
    from ai_quiz_overlay.services.pet_bridge.client import PetBridgeClient

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + 20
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
    results = {}

    def export(name: str, dim: bool = False) -> dict:
        path = out / f"{name}.png"
        response = client.call("bubble.export", {"path": str(path), "dim": dim})
        payload = response.get("payload", {})
        results[name] = {"ok": bool(payload.get("ok")), "path": str(path)}
        return results[name]

    basic = [
        {"type": "p", "text": "奶蛙先看题目给出的条件，再决定用哪个公式。"},
        {"type": "h", "text": "解题思路"},
        {"type": "code", "runs": [{"text": "x = (-b + sqrt(b*b - 4*a*c)) / (2*a)", "code": True}]},
        {"type": "list", "text": "第一步：整理已知量"},
        {"type": "quote", "text": "注意判别式要大于等于零。"},
        {"type": "p", "runs": [{"text": "所以答案取 ", "bold": False}, {"text": "x = 2", "bold": True}]},
    ]
    for theme in ("light", "dark"):
        client.call("bubble.show", {"blocks": basic, "theme": theme})
        time.sleep(0.6)
        export(f"basic-{theme}")

    long_text = ("这是一段用于测试截断的长文本，包含数字 1234567890 与公式 a^2+b^2=c^2。" * 900)[:65536]
    client.call("bubble.show", {"blocks": [{"type": "p", "text": long_text}], "theme": "light"})
    time.sleep(0.8)
    export("long-truncated")

    client.call("bubble.show", {"blocks": [{"type": "p", "text": "正在思考第一步……"}], "theme": "light"})
    for i in range(4):
        time.sleep(0.2)
        client.call("bubble.append", {"blocks": [{"type": "p", "text": f"第 {i + 1} 步：整理已知条件并代入公式。"}]})
    time.sleep(0.6)
    export("streaming")

    client.call("bubble.show", {"blocks": basic, "theme": "light"})
    dim_resp = client.call("bubble.dim", {"value": True})
    print("DIM_RESPONSE", dim_resp, flush=True)
    time.sleep(0.4)
    export("sleep-dim", dim=True)
    client.call("bubble.dim", {"value": False})

    (out / "export.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results), flush=True)
    client.close()
    return 0 if all(item["ok"] for item in results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
