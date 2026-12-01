"""Filesystem storage.

Writes go through a temp file and ``os.replace`` so a reader never sees a
half-written artifact.
"""

from __future__ import annotations

import asyncio
import os
import tempfile
from pathlib import Path


class LocalStorage:
    def __init__(self, root: Path) -> None:
        self._root = Path(root)
        self._root.mkdir(parents=True, exist_ok=True)

    @property
    def root(self) -> Path:
        return self._root

    def path(self, key: str) -> Path:
        candidate = (self._root / key).resolve()
        if self._root.resolve() not in candidate.parents:
            raise ValueError(f"key escapes storage root: {key!r}")
        return candidate

    async def put(self, key: str, data: bytes) -> str:
        await asyncio.to_thread(self._write_atomic, self.path(key), data)
        return key

    async def get(self, key: str) -> bytes:
        return await asyncio.to_thread(self.path(key).read_bytes)

    async def exists(self, key: str) -> bool:
        return await asyncio.to_thread(self.path(key).is_file)

    async def delete(self, key: str) -> None:
        target = self.path(key)
        await asyncio.to_thread(lambda: target.unlink(missing_ok=True))

    async def size(self, key: str) -> int:
        return await asyncio.to_thread(lambda: self.path(key).stat().st_size)

    async def list(self, prefix: str) -> list[str]:
        base = self.path(prefix)

        def walk() -> list[str]:
            if not base.is_dir():
                return []
            head = prefix.rstrip("/")
            return [
                f"{head}/{item.relative_to(base).as_posix()}"
                for item in sorted(base.rglob("*"))
                if item.is_file()
            ]

        return await asyncio.to_thread(walk)

    async def presigned_url(self, key: str, expires: int) -> str | None:
        return None

    async def delete_prefix(self, prefix: str) -> int:
        base = self.path(prefix)
        removed = 0
        if base.is_dir():
            for item in sorted(base.rglob("*"), reverse=True):
                if item.is_file():
                    item.unlink(missing_ok=True)
                    removed += 1
                elif item.is_dir():
                    item.rmdir()
            base.rmdir()
        return removed

    @staticmethod
    def _write_atomic(target: Path, data: bytes) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        handle, temp_path = tempfile.mkstemp(dir=target.parent, prefix=".tmp-")
        try:
            with os.fdopen(handle, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_path, target)
        except BaseException:
            Path(temp_path).unlink(missing_ok=True)
            raise
