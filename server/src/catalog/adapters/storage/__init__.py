"""Storage package."""

from catalog.adapters.storage.base import (
    Storage,
    artifact_key,
    blob_prefix,
    data_key,
    source_key,
)
from catalog.adapters.storage.local import LocalStorage

__all__ = [
    "LocalStorage",
    "Storage",
    "artifact_key",
    "blob_prefix",
    "data_key",
    "source_key",
]
