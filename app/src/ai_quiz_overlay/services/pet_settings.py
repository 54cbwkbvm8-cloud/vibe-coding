"""Lazy read/write of pet settings over the named-pipe bridge."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .pet_bridge import PetBridgeClient


def _default_pet_exe() -> str:
    override = os.environ.get("NAIWA_PET_EXE")
    if override:
        return override
    return str(Path(__file__).resolve().parents[4] / "pet-src" / "奶蛙桌宠.exe")


class PetSettingsService:
    def __init__(self, pet_exe: str | None = None) -> None:
        self._client: PetBridgeClient | None = None
        self._pet_exe = pet_exe or _default_pet_exe()

    @property
    def connected(self) -> bool:
        return self._client is not None and self._client.connected

    def connect(self, timeout_ms: int = 400) -> dict[str, Any] | None:
        if self.connected:
            return self.query()
        self.close()
        client = PetBridgeClient(expected_exe=self._pet_exe)
        try:
            client.connect(timeout_ms=timeout_ms)
            client.handshake(timeout_ms=max(600, timeout_ms))
            response = client.call("pet.query", {}, timeout_ms=800)
        except Exception:
            try:
                client.close()
            except Exception:
                pass
            return None
        self._client = client
        payload = response.get("payload", {})
        return payload if isinstance(payload, dict) else None

    def query(self, timeout_ms: int = 800) -> dict[str, Any] | None:
        if not self.connected:
            return None
        try:
            response = self._client.call("pet.query", {},
                                         timeout_ms=timeout_ms)
        except Exception:
            self.close()
            return None
        payload = response.get("payload", {})
        return payload if isinstance(payload, dict) else None

    def apply(self, values: dict[str, Any]) -> dict[str, Any] | None:
        if not self.connected:
            return None
        try:
            response = self._client.call("pet.set", {"values": values},
                                         timeout_ms=1200)
        except Exception:
            self.close()
            return None
        payload = response.get("payload", {})
        return payload if isinstance(payload, dict) else {}

    def close(self) -> None:
        if self._client is not None:
            try:
                self._client.close()
            except Exception:
                pass
            self._client = None
