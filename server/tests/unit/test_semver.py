from __future__ import annotations

import pytest

from catalog.domain.registry.semver import (
    InvalidVersion,
    bump_kind,
    is_valid,
    parse,
)


def test_parse_release() -> None:
    version = parse("2.1.0")
    assert (version.major, version.minor, version.patch) == (2, 1, 0)
    assert version.prerelease is None
    assert not version.is_prerelease


def test_parse_prerelease() -> None:
    version = parse("1.0.0-rc.1")
    assert version.prerelease == "rc.1"
    assert version.is_prerelease


@pytest.mark.parametrize("text", ["1", "1.0", "v1.0.0", "1.0.0.0", "01.0.0", ""])
def test_invalid_versions_rejected(text: str) -> None:
    assert not is_valid(text)
    with pytest.raises(InvalidVersion):
        parse(text)


def test_numeric_ordering_beats_lexicographic() -> None:
    assert parse("2.10.0") > parse("2.9.0")
    assert parse("10.0.0") > parse("9.9.9")


def test_release_sorts_above_prerelease() -> None:
    assert parse("1.0.0") > parse("1.0.0-rc.1")
    assert parse("1.0.0-rc.2") > parse("1.0.0-rc.1")
    assert parse("1.0.0-beta") > parse("1.0.0-alpha")


def test_numeric_identifier_sorts_below_alphanumeric() -> None:
    assert parse("1.0.0-alpha.1") < parse("1.0.0-alpha.beta")


def test_sorting_a_list() -> None:
    versions = ["2.0.0", "1.9.0", "2.10.0", "2.0.0-rc.1"]
    ordered = sorted(versions, key=lambda text: parse(text).sort_key())
    assert ordered == ["1.9.0", "2.0.0-rc.1", "2.0.0", "2.10.0"]


def test_bump_kind() -> None:
    assert bump_kind(parse("1.0.0"), parse("2.0.0")) == "major"
    assert bump_kind(parse("1.0.0"), parse("1.1.0")) == "minor"
    assert bump_kind(parse("1.0.0"), parse("1.0.1")) == "patch"
    assert bump_kind(parse("1.0.0"), parse("1.0.0")) == "none"
