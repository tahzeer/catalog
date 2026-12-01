"""Process-wide settings handle.

Cheap and explicit. The app factory loads settings once and stores them here, so
a handler can read them without threading a parameter through every call.
"""

from __future__ import annotations

from catalog.settings import Settings, load_settings

_settings: Settings | None = None


def set_settings(settings: Settings) -> Settings:
    global _settings
    _settings = settings
    return settings


def current_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = load_settings()
    return _settings


def reset_settings() -> None:
    """Test helper."""
    global _settings
    _settings = None
