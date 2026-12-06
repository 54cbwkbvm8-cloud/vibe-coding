"""The modern sidecar's versioned AI settings and read-only legacy fallback."""

from dataclasses import asdict, dataclass, replace
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from typing import Literal
import unicodedata

from ..config import AppConfig, ConfigError, DEFAULT_MODEL, DEFAULT_TIMEOUT_SECONDS, load_config
from .network_policy import OFFICIAL_API_ORIGIN


SETTINGS_FILE_NAME = "modern-ai-settings.json"
SETTINGS_SCHEMA = 1
PROVIDER = "deepseek"
_MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
_PROMPT_LIMIT = 4096
_SETTINGS_FILE_LIMIT = 16 * 1024
_EDITABLE_FIELDS = {"schema_version", "model", "mode", "timeout_seconds", "system_prompt"}
WorkMode = Literal["quiz", "global_assistant"]
SettingsSource = Literal["defaults", "legacy", "legacy_invalid", "saved"]


@dataclass(frozen=True)
class ModernAISettings:
    schema_version: int = SETTINGS_SCHEMA
    model: str = DEFAULT_MODEL
    mode: WorkMode = "quiz"
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS
    system_prompt: str | None = None

    @classmethod
    def parse(cls, value: object) -> "ModernAISettings":
        if not isinstance(value, dict) or set(value) != _EDITABLE_FIELDS:
            raise ValueError("invalid settings fields")
        version = value["schema_version"]
        model = value["model"]
        mode = value["mode"]
        timeout = value["timeout_seconds"]
        prompt = value["system_prompt"]
        if (type(version) is not int or version != SETTINGS_SCHEMA
                or not isinstance(model, str) or not _MODEL.fullmatch(model)
                or mode not in ("quiz", "global_assistant")
                or type(timeout) is not int or not 1 <= timeout <= 300):
            raise ValueError("invalid AI settings")
        if prompt is not None and (
            not isinstance(prompt, str) or not prompt.strip() or len(prompt.encode("utf-8")) > _PROMPT_LIMIT
            or any(unicodedata.category(char) == "Cc" and char not in "\n\r\t" for char in prompt)
        ):
            raise ValueError("invalid system prompt")
        return cls(version, model, mode, timeout, prompt)

    def document(self) -> dict:
        return {**asdict(self), "provider": PROVIDER, "origin": OFFICIAL_API_ORIGIN}


def require_official_origin(config: AppConfig) -> None:
    """The legacy DPAPI slot belongs only to the official DeepSeek HTTPS origin."""
    if config.access_method != "api" or config.base_url != OFFICIAL_API_ORIGIN:
        raise ConfigError("unsupported API configuration")


@dataclass(frozen=True)
class SettingsSnapshot:
    settings: ModernAISettings
    source: SettingsSource
    legacy: AppConfig

    def runtime(self) -> AppConfig:
        if self.source == "legacy_invalid":
            raise ConfigError("explicit settings confirmation required")
        config = replace(self.legacy, model=self.settings.model, work_mode=self.settings.mode,
                         timeout_seconds=self.settings.timeout_seconds)
        require_official_origin(config)
        return config


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("duplicate settings fields")
    return value


class ModernAISettingsStore:
    def __init__(self, path: Path, legacy_path: Path) -> None:
        self._path = path
        self._legacy_path = legacy_path

    def read(self) -> SettingsSnapshot:
        saved = self._read_saved()
        legacy, inherited, source = self._read_legacy()
        if saved is not None:
            return SettingsSnapshot(saved, "saved", legacy)
        return SettingsSnapshot(inherited, source, legacy)

    def write(self, settings: ModernAISettings) -> None:
        # An unsupported or damaged modern document has to be preserved for recovery.
        self._read_saved()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = None
        try:
            with NamedTemporaryFile(mode="w", dir=self._path.parent, prefix=".modern-ai-",
                                    suffix=".tmp", encoding="utf-8", delete=False) as temporary:
                temporary_path = Path(temporary.name)
                json.dump(settings.document(), temporary, ensure_ascii=False, allow_nan=False, indent=2)
                temporary.write("\n")
                temporary.flush()
                os.fsync(temporary.fileno())
            os.replace(temporary_path, self._path)
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    def _read_saved(self) -> ModernAISettings | None:
        try:
            with self._path.open("rb") as stream:
                encoded = stream.read(_SETTINGS_FILE_LIMIT + 1)
        except FileNotFoundError:
            return None
        try:
            if len(encoded) > _SETTINGS_FILE_LIMIT:
                raise ValueError("modern settings exceed their size limit")
            value = json.loads(encoded.decode("utf-8"), object_pairs_hook=_unique_object)
            if (not isinstance(value, dict) or value.pop("provider", None) != PROVIDER
                    or value.pop("origin", None) != OFFICIAL_API_ORIGIN):
                raise ValueError("invalid application provider binding")
            return ModernAISettings.parse(value)
        except (ValueError, RecursionError) as exc:
            raise ConfigError("invalid modern AI settings") from exc

    def _read_legacy(self) -> tuple[AppConfig, ModernAISettings, SettingsSource]:
        try:
            self._legacy_path.stat()
        except FileNotFoundError:
            return AppConfig(), ModernAISettings(), "defaults"
        except OSError:
            return AppConfig(), ModernAISettings(), "legacy_invalid"
        try:
            config = load_config(self._legacy_path, persist=False)
            require_official_origin(config)
            inherited = ModernAISettings.parse({"schema_version": SETTINGS_SCHEMA, "model": config.model,
                                                "mode": config.work_mode, "timeout_seconds": config.timeout_seconds,
                                                "system_prompt": None})
        except (OSError, ValueError, RuntimeError):
            return AppConfig(), ModernAISettings(), "legacy_invalid"
        return config, inherited, "legacy"
