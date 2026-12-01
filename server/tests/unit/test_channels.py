from __future__ import annotations

from catalog.domain.registry.channels import is_forward, resolve


def test_empty_template_has_no_channels() -> None:
    assert resolve([]) == {"latest": None, "stable": None, "beta": None}


def test_release_becomes_latest_and_stable() -> None:
    channels = resolve(["1.0.0", "1.1.0"])
    assert channels == {"latest": "1.1.0", "stable": "1.1.0", "beta": None}


def test_prerelease_becomes_latest_and_beta() -> None:
    channels = resolve(["1.0.0", "1.1.0-rc.1"])
    assert channels["latest"] == "1.1.0-rc.1"
    assert channels["stable"] == "1.0.0"
    assert channels["beta"] == "1.1.0-rc.1"


def test_semver_ordering_not_lexicographic() -> None:
    channels = resolve(["2.9.0", "2.10.0"])
    assert channels["latest"] == "2.10.0"


def test_invalid_versions_are_ignored() -> None:
    channels = resolve(["1.0.0", "not-a-version"])
    assert channels["latest"] == "1.0.0"


def test_forward_only() -> None:
    assert is_forward(None, "1.0.0")
    assert is_forward("1.0.0", "1.0.1")
    assert not is_forward("1.0.1", "1.0.0")
    assert not is_forward("1.0.0", "1.0.0")
    assert not is_forward("1.0.0", "garbage")
