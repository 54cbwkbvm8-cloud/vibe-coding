"""Acceptance-only service using the production network stack and a synthetic loopback origin."""
from dataclasses import replace
import os
from urllib.parse import urlsplit

from ai_quiz_overlay.config import AppConfig, get_config_path
from ai_quiz_overlay.credentials import delete_api_key, get_api_key_path, load_api_key, save_api_key
from ai_quiz_overlay.services.modern_ai_settings import ModernAISettingsStore, SETTINGS_FILE_NAME
from ai_quiz_overlay.services.ai_service import AIService, run_stdio


def main() -> int:
    origin = os.environ.get("NAIWA_M2_FIXTURE_ORIGIN", "")
    parsed = urlsplit(origin)
    if parsed.scheme != "http" or not parsed.port or origin != f"http://127.0.0.1:{parsed.port}":
        return 2
    config = replace(AppConfig(), base_url=origin, timeout_seconds=1)
    if os.environ.get("NAIWA_M3_SOAK_FIXTURE") == "1":
        config = replace(config, model="naiwa-m3-loopback-fixture")
    if os.environ.get("NAIWA_M4_FIXTURE") == "1":
        legacy = get_config_path()

        class LoopbackService(AIService):
            def _configuration(self):
                effective, prompt = super()._configuration()
                return replace(effective, base_url=origin, timeout_seconds=1), prompt

            def _credential(self, _: AppConfig):
                return self.read_key()

        store = ModernAISettingsStore(legacy.with_name(SETTINGS_FILE_NAME), legacy)
        return run_stdio(LoopbackService(lambda: config, load_api_key, get_api_key_path().is_file,
                                         save_api_key, settings=store, delete_key=delete_api_key))
    return run_stdio(AIService(lambda: config, lambda: "synthetic-key", lambda: True))


if __name__ == "__main__":
    raise SystemExit(main())
