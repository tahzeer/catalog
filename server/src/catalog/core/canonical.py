"""JSON canonicalization.

The hash of a render depends on these bytes, so the rules are narrow and fixed:

- object keys sorted
- no insignificant whitespace
- integers and integral floats collapse to the same value
- NaN and infinity rejected

Changing anything here changes every content hash, which invalidates the cache.
Treat it as a wire format.
"""

from __future__ import annotations

import json
import math
from typing import Any

__all__ = ["canonical_bytes", "canonicalize"]


class CanonicalizationError(ValueError):
    pass


def _normalize(value: Any, path: str) -> Any:
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key in value:
            if not isinstance(key, str):
                raise CanonicalizationError(f"{path}: object keys must be strings")
            out[key] = _normalize(value[key], f"{path}/{key}")
        return {key: out[key] for key in sorted(out)}

    if isinstance(value, (list, tuple)):
        return [_normalize(item, f"{path}/{index}") for index, item in enumerate(value)]

    if isinstance(value, bool):
        return value

    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            raise CanonicalizationError(f"{path}: NaN and infinity are not allowed")
        if value.is_integer():
            return int(value)
        return value

    if value is None or isinstance(value, (str, int)):
        return value

    raise CanonicalizationError(f"{path}: unsupported type {type(value).__name__}")


def canonicalize(value: Any) -> Any:
    return _normalize(value, "")


def canonical_bytes(value: Any) -> bytes:
    normalized = canonicalize(value)
    return json.dumps(
        normalized,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
