"""Channel resolution.

Channels are per template and only move forward. Resolution is done here rather
than in SQL because semver ordering is not lexicographic.
"""

from __future__ import annotations

from collections.abc import Iterable

from catalog.domain.registry.semver import InvalidVersion, Version, parse

CHANNELS = ("latest", "stable", "beta")


def _sorted_versions(versions: Iterable[str]) -> list[tuple[Version, str]]:
    parsed: list[tuple[Version, str]] = []
    for text in versions:
        try:
            parsed.append((parse(text), text))
        except InvalidVersion:
            continue
    parsed.sort(key=lambda item: item[0].sort_key(), reverse=True)
    return parsed


def resolve(versions: Iterable[str]) -> dict[str, str | None]:
    """Map each channel to a version string, or None when empty.

    latest  highest published version of any kind
    stable  highest non-prerelease
    beta    highest prerelease
    """
    ordered = _sorted_versions(versions)

    latest = ordered[0][1] if ordered else None
    stable = next((text for version, text in ordered if not version.is_prerelease), None)
    beta = next((text for version, text in ordered if version.is_prerelease), None)

    return {"latest": latest, "stable": stable, "beta": beta}


def is_forward(previous: str | None, candidate: str) -> bool:
    """A channel may only move to a higher version."""
    if previous is None:
        return True
    try:
        return parse(candidate) > parse(previous)
    except InvalidVersion:
        return False
