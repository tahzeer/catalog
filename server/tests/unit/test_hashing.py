from __future__ import annotations

from catalog.core.hashing import (
    content_hash,
    data_hash,
    sha256_hex,
    sign_artifact,
    verify_artifact,
)

SECRET = b"0123456789abcdef0123456789abcdef"
VERSION_HASH = bytes(range(32))


def _hash(**overrides: object) -> str:
    params: dict[str, object] = {
        "version_content_hash": VERSION_HASH,
        "canonical_data": b'{"a":1}',
        "format": "pdf",
        "engine_id": "typst-0.13.1@sha256:abc",
        "canonical_options": b"{}",
    }
    params.update(overrides)
    return content_hash(**params)  # type: ignore[arg-type]


def test_hash_is_stable() -> None:
    assert _hash() == _hash()


def test_format_is_part_of_the_hash() -> None:
    # Regression: without format in the key, PNG and PDF collide.
    assert _hash(format="pdf") != _hash(format="png")
    assert _hash(format="png") != _hash(format="svg")


def test_data_changes_the_hash() -> None:
    assert _hash(canonical_data=b'{"a":1}') != _hash(canonical_data=b'{"a":2}')


def test_options_change_the_hash() -> None:
    assert _hash(canonical_options=b"{}") != _hash(canonical_options=b'{"watermark":true}')


def test_engine_changes_the_hash() -> None:
    assert _hash(engine_id="typst-0.13.1@sha256:abc") != _hash(engine_id="typst-0.14.0@sha256:def")


def test_fields_are_length_framed() -> None:
    # "ab" + "c" must not collide with "a" + "bc".
    left = _hash(canonical_data=b"ab", engine_id="c")
    right = _hash(canonical_data=b"a", engine_id="bc")
    assert left != right


def test_hash_has_prefix() -> None:
    assert _hash().startswith("sha256:")


def test_data_hash_is_sha256() -> None:
    assert data_hash(b"x").hex() == sha256_hex(b"x")


def test_signed_url_roundtrip() -> None:
    digest = "9f2c"
    exp = 2_000_000_000
    signature = sign_artifact(SECRET, digest, exp)
    assert verify_artifact(SECRET, digest, exp, signature, now=1_900_000_000)
    assert not verify_artifact(SECRET, digest, exp, signature, now=2_000_000_001)
    assert not verify_artifact(SECRET, digest, exp + 1, signature, now=1_900_000_000)
    assert not verify_artifact(b"other", digest, exp, signature, now=1_900_000_000)
