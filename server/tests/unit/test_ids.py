from __future__ import annotations

import uuid

import pytest

from catalog.core.ids import KINDS, decode, encode, new_id, parse_id, uuid7


def test_uuid7_version_and_variant() -> None:
    value = uuid7()
    assert value.version == 7
    assert value.variant == uuid.RFC_4122


def test_uuid7_is_time_ordered() -> None:
    values = [uuid7() for _ in range(1000)]
    assert values == sorted(values)


def test_encode_roundtrip() -> None:
    value = uuid7()
    assert decode(encode(value)) == value
    assert len(encode(value)) == 26


def test_new_id_prefix() -> None:
    for kind in KINDS:
        value = new_id(kind)
        assert value.startswith(f"{kind}_")
        prefix, parsed = parse_id(value)
        assert prefix == kind
        assert parsed.version == 7


def test_new_id_rejects_unknown_kind() -> None:
    with pytest.raises(ValueError):
        new_id("nope")


def test_parse_id_rejects_malformed() -> None:
    with pytest.raises(ValueError):
        parse_id("nodash")
    with pytest.raises(ValueError):
        parse_id("zzz_0000")
