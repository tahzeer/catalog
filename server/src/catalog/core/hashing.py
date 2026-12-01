"""Hashing and artifact signatures.

Two rules that are easy to get wrong and expensive to fix later:

1. ``format`` is part of the content hash. Without it a PNG request collides
   with a cached PDF and silently returns the wrong bytes.
2. Every field is length-prefixed before hashing. Concatenating raw fields lets
   ``"ab" + "c"`` collide with ``"a" + "bc"``.
"""

from __future__ import annotations

import hashlib
import hmac
from collections.abc import Iterable

__all__ = [
    "content_hash",
    "data_hash",
    "options_hash",
    "sha256",
    "sha256_hex",
    "sign_artifact",
    "verify_artifact",
]

_SHA256_PREFIX = "sha256:"


def sha256(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _framed(parts: Iterable[bytes | str]) -> bytes:
    buffer = bytearray()
    for part in parts:
        encoded = part.encode("utf-8") if isinstance(part, str) else part
        buffer += len(encoded).to_bytes(4, "big")
        buffer += encoded
    return bytes(buffer)


def data_hash(canonical_data: bytes) -> bytes:
    return sha256(canonical_data)


def options_hash(canonical_options: bytes) -> bytes:
    return sha256(canonical_options)


def content_hash(
    *,
    version_content_hash: bytes,
    canonical_data: bytes,
    format: str,
    engine_id: str,
    canonical_options: bytes = b"{}",
) -> str:
    """The cache key. Prefix included so it is obviously not a bare digest."""
    digest = sha256(
        _framed(
            [
                b"catalog/v1",
                version_content_hash,
                sha256(canonical_data),
                format,
                engine_id,
                sha256(canonical_options),
            ]
        )
    )
    return _SHA256_PREFIX + digest.hex()


def sign_artifact(secret: bytes, sha256_digest: str, exp: int) -> str:
    message = f"{sha256_digest}:{exp}".encode()
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def verify_artifact(
    secret: bytes, sha256_digest: str, exp: int, signature: str, *, now: int
) -> bool:
    if exp < now:
        return False
    expected = sign_artifact(secret, sha256_digest, exp)
    return hmac.compare_digest(expected, signature)
