from __future__ import annotations

from pathlib import Path

import pytest

from catalog.adapters.storage.local import LocalStorage


async def test_put_get_roundtrip(tmp_path: Path) -> None:
    store = LocalStorage(tmp_path)
    await store.put("artifacts/abc", b"hello")
    assert await store.exists("artifacts/abc")
    assert await store.get("artifacts/abc") == b"hello"
    assert await store.size("artifacts/abc") == 5


async def test_put_overwrites_atomically(tmp_path: Path) -> None:
    store = LocalStorage(tmp_path)
    await store.put("artifacts/abc", b"one")
    await store.put("artifacts/abc", b"two")
    assert await store.get("artifacts/abc") == b"two"


async def test_delete_is_idempotent(tmp_path: Path) -> None:
    store = LocalStorage(tmp_path)
    await store.put("artifacts/abc", b"x")
    await store.delete("artifacts/abc")
    await store.delete("artifacts/abc")
    assert not await store.exists("artifacts/abc")


async def test_key_escape_is_rejected(tmp_path: Path) -> None:
    store = LocalStorage(tmp_path)
    with pytest.raises(ValueError):
        store.path("../etc/passwd")
    with pytest.raises(ValueError):
        await store.put("../../escape", b"x")


async def test_delete_prefix_removes_tree(tmp_path: Path) -> None:
    store = LocalStorage(tmp_path)
    await store.put("blobs/abc/main.typ", b"x")
    await store.put("blobs/abc/lib/helpers.typ", b"y")
    removed = await store.delete_prefix("blobs/abc")
    assert removed == 2
    assert not (tmp_path / "blobs" / "abc").exists()


async def test_missing_key_raises(tmp_path: Path) -> None:
    store = LocalStorage(tmp_path)
    with pytest.raises(FileNotFoundError):
        await store.get("artifacts/missing")
