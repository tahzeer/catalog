"""Semantic version parsing and ordering.

``version`` is a text column, so ordering must happen here. Lexicographic
ordering puts 2.10.0 before 2.9.0, which silently resolves the wrong version.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_SEMVER = re.compile(
    r"^(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)"
    r"(?:-(?P<pre>[0-9A-Za-z.-]+))?$"
)


class InvalidVersion(ValueError):
    pass


@dataclass(frozen=True)
class Version:
    major: int
    minor: int
    patch: int
    prerelease: str | None = None

    @property
    def is_prerelease(self) -> bool:
        return self.prerelease is not None

    def sort_key(self) -> tuple:
        # A release sorts above its prereleases: 1.0.0 > 1.0.0-rc.1
        prerelease_key = (
            (1, ())
            if not self.prerelease
            else (0, tuple(_identifier_key(item) for item in self.prerelease.split(".")))
        )
        return (self.major, self.minor, self.patch, prerelease_key)

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, Version):
            return NotImplemented
        return self.sort_key() < other.sort_key()

    def __le__(self, other: object) -> bool:
        if not isinstance(other, Version):
            return NotImplemented
        return self.sort_key() <= other.sort_key()

    def __gt__(self, other: object) -> bool:
        if not isinstance(other, Version):
            return NotImplemented
        return self.sort_key() > other.sort_key()

    def __ge__(self, other: object) -> bool:
        if not isinstance(other, Version):
            return NotImplemented
        return self.sort_key() >= other.sort_key()


def _identifier_key(identifier: str) -> tuple[int, int | str]:
    # Numeric identifiers compare numerically and sort below alphanumeric ones.
    if identifier.isdigit():
        return (0, int(identifier))
    return (1, identifier)


def parse(text: str) -> Version:
    match = _SEMVER.match(text.strip())
    if not match:
        raise InvalidVersion(f"not a valid semantic version: {text!r}")
    return Version(
        major=int(match.group("major")),
        minor=int(match.group("minor")),
        patch=int(match.group("patch")),
        prerelease=match.group("pre"),
    )


def is_valid(text: str) -> bool:
    try:
        parse(text)
    except InvalidVersion:
        return False
    return True


def bump_kind(previous: Version, current: Version) -> str:
    """Classify the change for the publish check."""
    if (current.major, current.minor, current.patch) == (
        previous.major,
        previous.minor,
        previous.patch,
    ):
        return "prerelease" if current.prerelease != previous.prerelease else "none"
    if current.major != previous.major:
        return "major"
    if current.minor != previous.minor:
        return "minor"
    return "patch"
