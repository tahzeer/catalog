"""Storage contract.

Keys are slash-separated paths inside one bucket or one directory. Nothing here
knows whether the bytes live on a disk or in object storage.
"""

from __future__ import annotations

from typing import Protocol


class Storage(Protocol):
    async def put(self, key: str, data: bytes) -> str: ...

    async def get(self, key: str) -> bytes: ...

    async def exists(self, key: str) -> bool: ...

    async def delete(self, key: str) -> None: ...

    async def size(self, key: str) -> int: ...

    async def list(self, prefix: str) -> list[str]:
        """Every key under a prefix, relative to the storage root."""
        ...

    async def presigned_url(self, key: str, expires: int) -> str | None:
        """A time-limited URL, or None when the backend streams bytes instead."""
        ...


def artifact_key(sha256_hex: str) -> str:
    return f"artifacts/{sha256_hex}"


def source_key(sha256_hex: str) -> str:
    return f"source/{sha256_hex}.zip"


def blob_prefix(content_hash: str) -> str:
    return f"blobs/{content_hash.replace('sha256:', '')}"


def data_key(sha256_hex: str) -> str:
    return f"data/{sha256_hex}"
