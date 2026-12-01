"""Process-wide handles.

The app factory loads settings once, and startup attaches the database and
storage. Handlers and MCP tools read them from here.
"""

from __future__ import annotations

from catalog.adapters.storage.local import LocalStorage
from catalog.core.settings import Settings, load_settings
from catalog.db import Database

_settings: Settings | None = None
_db: Database | None = None
_storage: LocalStorage | None = None


def set_settings(settings: Settings) -> Settings:
    global _settings
    _settings = settings
    return settings


def current_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = load_settings()
    return _settings


def set_backend(db: Database, storage: LocalStorage) -> None:
    global _db, _storage
    _db = db
    _storage = storage


def current_db() -> Database:
    if _db is None:
        from catalog.core.errors import CatalogError

        raise CatalogError("unavailable", "database is not reachable")
    return _db


def current_storage() -> LocalStorage:
    if _storage is None:
        from catalog.core.errors import CatalogError

        raise CatalogError("unavailable", "storage is not configured")
    return _storage


def reset() -> None:
    global _settings, _db, _storage
    _settings = None
    _db = None
    _storage = None
