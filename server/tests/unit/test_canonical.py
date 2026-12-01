from __future__ import annotations

import pytest

from catalog.core.canonical import CanonicalizationError, canonical_bytes, canonicalize


def test_keys_are_sorted() -> None:
    assert canonical_bytes({"b": 1, "a": 2}) == b'{"a":2,"b":1}'


def test_whitespace_is_absent() -> None:
    assert canonical_bytes({"a": [1, 2], "b": {"c": 3}}) == b'{"a":[1,2],"b":{"c":3}}'


def test_integral_floats_collapse_to_int() -> None:
    assert canonical_bytes({"n": 1.0}) == canonical_bytes({"n": 1})


def test_fractional_floats_survive() -> None:
    assert canonical_bytes({"n": 1.5}) == b'{"n":1.5}'


def test_unicode_is_not_escaped() -> None:
    assert canonical_bytes({"name": "à¤…à¤®à¤¿à¤¤"}) == '{"name":"à¤…à¤®à¤¿à¤¤"}'.encode()


def test_key_order_does_not_change_output() -> None:
    left = canonical_bytes({"z": 1, "a": {"y": 2, "b": 3}})
    right = canonical_bytes({"a": {"b": 3, "y": 2}, "z": 1})
    assert left == right


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_numbers_rejected(value: float) -> None:
    with pytest.raises(CanonicalizationError):
        canonicalize({"n": value})


def test_unsupported_types_rejected() -> None:
    with pytest.raises(CanonicalizationError):
        canonicalize({"n": object()})


def test_non_string_keys_rejected() -> None:
    with pytest.raises(CanonicalizationError):
        canonicalize({1: "one"})


def test_bools_are_not_integers() -> None:
    assert canonical_bytes({"flag": True}) == b'{"flag":true}'
