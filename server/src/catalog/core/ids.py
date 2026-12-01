"""Prefixed identifiers.

Primary keys are UUIDv7, generated here rather than in Postgres. Postgres 16 has
no ``uuidv7()``; that arrived in 18, and ``gen_random_uuid()`` produces v4.

Public ids are a kind prefix plus a lowercase base32 encoding of the UUID, so
they sort by time and are safe to paste in a URL.
"""

from __future__ import annotations

import os
import threading
import time
import uuid

_ALPHABET = "0123456789abcdefghjkmnpqrstvwxyz"
_BITS = 5
_MASK = 31

_lock = threading.Lock()
_last_ms = 0
_counter = 0

KINDS = frozenset({"rnd", "bat", "tpl", "key", "req"})


def uuid7() -> uuid.UUID:
    """RFC 9562 UUIDv7. Monotonic within a millisecond, thread safe."""
    global _last_ms, _counter

    with _lock:
        now_ms = time.time_ns() // 1_000_000
        if now_ms <= _last_ms:
            _counter += 1
        else:
            _last_ms = now_ms
            _counter = 0

        if _counter >= 0xFFF:
            # More than 4096 ids in one millisecond: borrow the next millisecond.
            _last_ms += 1
            now_ms = _last_ms
            _counter = 0

        rand_b = int.from_bytes(os.urandom(8), "big") & ((1 << 62) - 1)

        value = (now_ms & ((1 << 48) - 1)) << 80
        value |= 0x7 << 76
        value |= (_counter & 0xFFF) << 64
        value |= 0x2 << 62
        value |= rand_b

        return uuid.UUID(int=value)


def encode(value: uuid.UUID) -> str:
    """Base32, Crockford alphabet, no padding, lowercase."""
    out: list[str] = []
    bits = 0
    buffer = 0
    for byte in value.bytes:
        buffer = (buffer << 8) | byte
        bits += 8
        while bits >= _BITS:
            bits -= _BITS
            out.append(_ALPHABET[(buffer >> bits) & _MASK])
    if bits:
        out.append(_ALPHABET[(buffer << (_BITS - bits)) & _MASK])
    return "".join(out)


def decode(text: str) -> uuid.UUID:
    bits = 0
    buffer = 0
    raw = bytearray()
    for char in text.lower():
        try:
            index = _ALPHABET.index(char)
        except ValueError as exc:
            raise ValueError(f"invalid base32 character: {char!r}") from exc
        buffer = (buffer << _BITS) | index
        bits += _BITS
        if bits >= 8:
            bits -= 8
            raw.append((buffer >> bits) & 0xFF)
    if len(raw) != 16:
        raise ValueError(f"expected 16 bytes, decoded {len(raw)}")
    return uuid.UUID(bytes=bytes(raw))


def new_id(kind: str) -> str:
    if kind not in KINDS:
        raise ValueError(f"unknown id kind: {kind!r}")
    return f"{kind}_{encode(uuid7())}"


def parse_id(value: str) -> tuple[str, uuid.UUID]:
    prefix, _, body = value.partition("_")
    if not body or prefix not in KINDS:
        raise ValueError(f"malformed id: {value!r}")
    return prefix, decode(body)
