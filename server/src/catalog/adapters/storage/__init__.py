"""Storage package."""

from __future__ import annotations

from pathlib import Path

from catalog.adapters.storage.base import (
    Storage,
    artifact_key,
    blob_prefix,
    data_key,
    source_key,
)
from catalog.adapters.storage.local import LocalStorage
from catalog.adapters.storage.s3 import S3Storage
from catalog.core.settings import Settings


def build_storage(settings: Settings) -> Storage:
    if settings.storage == "s3":
        return S3Storage.from_settings(settings)
    return LocalStorage(Path(settings.data_dir))


__all__ = [
    "LocalStorage",
    "S3Storage",
    "Storage",
    "artifact_key",
    "blob_prefix",
    "build_storage",
    "data_key",
    "source_key",
]
