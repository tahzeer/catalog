from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from minio.error import S3Error

from catalog.adapters.storage import S3Storage, build_storage
from catalog.core.settings import Settings


class FakeBody:
    def __init__(self, data: bytes) -> None:
        self._data = data

    def read(self) -> bytes:
        return self._data

    def close(self) -> None:
        pass

    def release_conn(self) -> None:
        pass


class FakeStat:
    def __init__(self, size: int) -> None:
        self.size = size


class FakeObject:
    def __init__(self, name: str) -> None:
        self.object_name = name


def missing(key: str) -> S3Error:
    return S3Error(None, "NoSuchKey", "missing", key, None, None)  # type: ignore[arg-type]


class FakeClient:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.bucket_exists = True

    def put_object(self, bucket: str, key: str, data: Any, length: int) -> None:
        self.objects[key] = data.read()

    def get_object(self, bucket: str, key: str) -> FakeBody:
        if key not in self.objects:
            raise missing(key)
        return FakeBody(self.objects[key])

    def stat_object(self, bucket: str, key: str) -> FakeStat:
        if key not in self.objects:
            raise missing(key)
        return FakeStat(len(self.objects[key]))

    def remove_object(self, bucket: str, key: str) -> None:
        self.objects.pop(key, None)

    def list_objects(self, bucket: str, prefix: str, recursive: bool = True):
        return [FakeObject(name) for name in sorted(self.objects) if name.startswith(prefix)]

    def presigned_get_object(self, bucket: str, key: str, expires: timedelta) -> str:
        return f"https://objects.test/{bucket}/{key}?expires={int(expires.total_seconds())}"


@pytest.fixture
def storage() -> tuple[S3Storage, FakeClient]:
    client = FakeClient()
    return S3Storage(client, "catalog"), client  # type: ignore[arg-type]


async def test_put_and_get_roundtrip(storage) -> None:  # type: ignore[no-untyped-def]
    store, _ = storage
    await store.put("artifacts/abc", b"hello")
    assert await store.get("artifacts/abc") == b"hello"


async def test_missing_key_raises_file_not_found(storage) -> None:  # type: ignore[no-untyped-def]
    store, _ = storage
    with pytest.raises(FileNotFoundError):
        await store.get("artifacts/nope")


async def test_exists(storage) -> None:  # type: ignore[no-untyped-def]
    store, _ = storage
    await store.put("artifacts/abc", b"x")
    assert await store.exists("artifacts/abc") is True
    assert await store.exists("artifacts/missing") is False


async def test_size(storage) -> None:  # type: ignore[no-untyped-def]
    store, _ = storage
    await store.put("artifacts/abc", b"12345")
    assert await store.size("artifacts/abc") == 5


async def test_delete(storage) -> None:  # type: ignore[no-untyped-def]
    store, client = storage
    await store.put("artifacts/abc", b"x")
    await store.delete("artifacts/abc")
    assert "artifacts/abc" not in client.objects


async def test_list_is_prefixed(storage) -> None:  # type: ignore[no-untyped-def]
    store, _ = storage
    await store.put("blobs/abc/main.typ", b"a")
    await store.put("blobs/abc/lib/helpers.typ", b"b")
    await store.put("blobs/other/main.typ", b"c")

    keys = await store.list("blobs/abc")

    assert keys == ["blobs/abc/lib/helpers.typ", "blobs/abc/main.typ"]


async def test_presigned_url_is_returned(storage) -> None:  # type: ignore[no-untyped-def]
    store, _ = storage
    url = await store.presigned_url("artifacts/abc", 300)
    assert url is not None
    assert "objects.test" in url


def test_build_storage_selects_s3() -> None:
    settings = Settings(
        **{
            "database_url": "postgresql://x/y",
            "storage": "s3",
            "s3_endpoint": "play.min.io:9000",
            "s3_access_key": "key",
            "s3_secret_key": "secret",
            "s3_bucket": "catalog",
            "_env_file": None,
        }
    )
    assert isinstance(build_storage(settings), S3Storage)


def test_s3_requires_credentials() -> None:
    settings = Settings(
        **{
            "database_url": "postgresql://x/y",
            "storage": "s3",
            "s3_endpoint": "",
            "s3_bucket": "",
            "_env_file": None,
        }
    )
    problems = settings.validate_settings()
    assert any("S3_ENDPOINT" in problem for problem in problems)
    assert any("S3_BUCKET" in problem for problem in problems)
