"""Acceptance-only service using the production network stack and a synthetic loopback origin."""
from dataclasses import replace
import os
from urllib.parse import urlsplit

from ai_quiz_overlay.config import AppConfig
from ai_quiz_overlay.services.ai_service import AIService, run_stdio


def main() -> int:
    origin = os.environ.get("NAIWA_M2_FIXTURE_ORIGIN", "")
    parsed = urlsplit(origin)
    if parsed.scheme != "http" or not parsed.port or origin != f"http://127.0.0.1:{parsed.port}":
        return 2
    config = replace(AppConfig(), base_url=origin, timeout_seconds=1)
    if os.environ.get("NAIWA_M3_SOAK_FIXTURE") == "1":
        config = replace(config, model="naiwa-m3-loopback-fixture")
    return run_stdio(AIService(lambda: config, lambda: "synthetic-key", lambda: True))


if __name__ == "__main__":
    raise SystemExit(main())
