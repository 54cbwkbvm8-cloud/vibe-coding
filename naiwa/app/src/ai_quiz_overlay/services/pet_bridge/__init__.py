"""Bridge protocol, named-pipe transport and client for the desktop pet.

The transport and client are Windows-only. Keep the protocol importable on
other platforms (tests and tooling), so the Windows modules are loaded lazily.
"""

from __future__ import annotations

from typing import Any

from .protocol import (
    MAX_FRAME,
    PROTOCOL_VERSION,
    ProtocolError,
    current_sid,
    decode_message,
    encode_frame,
    pipe_name,
    sid_hash,
)

__all__ = [
    "MAX_FRAME",
    "PROTOCOL_VERSION",
    "BridgeIdentityError",
    "PetBridgeClient",
    "ProtocolError",
    "current_sid",
    "decode_message",
    "encode_frame",
    "pipe_name",
    "sid_hash",
]


def __getattr__(name: str) -> Any:
    if name in ("PetBridgeClient", "BridgeIdentityError"):
        from .client import BridgeIdentityError, PetBridgeClient

        return {
            "PetBridgeClient": PetBridgeClient,
            "BridgeIdentityError": BridgeIdentityError,
        }[name]
    raise AttributeError(name)