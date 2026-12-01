"""S3-compatible object storage, via the MinIO SDK.

Works against MinIO, AWS S3, Cloudflare R2 and anything else that speaks the
same API. The SDK is synchronous, so every call is pushed to a thread.

Downloads hand back a presigned URL rather than bytes: the whole point of
object storage is that the API does not stream the file through itself.
"""

from __future__ import annotations

import asyncio
import io
from datetime import timedelta

from minio import Minio
from minio.error import S3Error

from catalog.core.settings import Settings

_MISSING = {"NoSuchKey", "NoSuchObject", "NoSuchBucket", "XMinioInvalidObjectName"}


class S3Storage:
    def __init__(self, client: Minio, bucket: str) -> None:
        self._client = client
        self._bucket = bucket

    @classmethod
    def from_settings(cls, settings: Settings) -> S3Storage:
        client = Minio(
            settings.s3_endpoint,
            access_key=settings.s3_access_key,
            secret_key=settings.s3_secret_key,
            secure=settings.s3_secure,
            region=settings.s3_region or None,
        )
        return cls(client, settings.s3_bucket)

    def ensure_bucket(self) -> None:
        if not self._client.bucket_exists(self._bucket):
            self._client.make_bucket(self._bucket)

    async def put(self, key: str, data: bytes) -> str:
        def upload() -> None:
            self._client.put_object(self._bucket, key, io.BytesIO(data), length=len(data))

        await asyncio.to_thread(upload)
        return key

    async def get(self, key: str) -> bytes:
        def download() -> bytes:
            response = self._client.get_object(self._bucket, key)
            try:
                return response.read()
            finally:
                response.close()
                response.release_conn()

        try:
            return await asyncio.to_thread(download)
        except S3Error as exc:
            raise self._translate(exc, key) from exc

    async def exists(self, key: str) -> bool:
        try:
            await asyncio.to_thread(self._client.stat_object, self._bucket, key)
        except S3Error as exc:
            if exc.code in _MISSING:
                return False
            raise
        return True

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self._client.remove_object, self._bucket, key)

    async def size(self, key: str) -> int:
        try:
            stat = await asyncio.to_thread(self._client.stat_object, self._bucket, key)
        except S3Error as exc:
            raise self._translate(exc, key) from exc
        return int(stat.size or 0)

    async def list(self, prefix: str) -> list[str]:
        def walk() -> list[str]:
            head = prefix.rstrip("/") + "/"
            return [
                item.object_name
                for item in self._client.list_objects(self._bucket, prefix=head, recursive=True)
                if item.object_name and not item.object_name.endswith("/")
            ]

        return await asyncio.to_thread(walk)

    async def presigned_url(self, key: str, expires: int) -> str | None:
        return await asyncio.to_thread(
            self._client.presigned_get_object,
            self._bucket,
            key,
            timedelta(seconds=expires),
        )

    @staticmethod
    def _translate(exc: S3Error, key: str) -> Exception:
        if exc.code in _MISSING:
            return FileNotFoundError(key)
        return exc
