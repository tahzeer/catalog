"""Render service.

Validation, resolution, cache lookup and job creation. Waiting is separate so a
caller can choose between a synchronous response and a handle.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

import asyncpg

from catalog.adapters.storage.base import Storage, data_key
from catalog.core import hashing
from catalog.core.canonical import canonical_bytes
from catalog.core.errors import CatalogError, FieldError
from catalog.core.ids import uuid7
from catalog.core.settings import Settings
from catalog.db import Database
from catalog.domain.registry import repository


@dataclass(frozen=True)
class RenderRequest:
    template: str
    version: str | None = None
    channel: str | None = None
    format: str = "pdf"
    options: dict[str, Any] | None = None
    data: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PreparedRender:
    id: str
    status: str
    cache_hit: bool
    version: repository.VersionRecord
    content_hash: str
    canonical_data: bytes


def split_template(reference: str) -> tuple[str, str]:
    namespace, _, slug = reference.partition("/")
    if not namespace or not slug or "/" in slug:
        raise CatalogError("bad-request", f"template must be namespace/slug, got {reference!r}")
    return namespace, slug


def version_ref(version: str | None) -> tuple[str | None, str | None]:
    """Split a caller's version string into (exact, channel)."""
    if version is None:
        return None, "stable"
    if version[:1].isdigit():
        return version, None
    return None, version


async def prepare(
    db: Database,
    storage: Storage,
    settings: Settings,
    *,
    account_id: str,
    api_key_id: str | None,
    request: RenderRequest,
    batch_id: str | None = None,
    item_index: int | None = None,
) -> PreparedRender:
    if request.format not in ("pdf", "svg", "png"):
        raise CatalogError("bad-request", f"unsupported format: {request.format}")

    namespace, slug = split_template(request.template)
    version = await repository.resolve(
        db, namespace=namespace, slug=slug, version=request.version, channel=request.channel
    )

    errors = repository.validation_errors(version.schema, request.data)
    if errors:
        count = len(errors)
        detail = f"{count} field{'s are' if count != 1 else ' is'} invalid"
        raise CatalogError("schema-invalid", detail, errors=errors)

    canonical_data = canonical_bytes(request.data)
    canonical_options = canonical_bytes(request.options or {})
    content = hashing.content_hash(
        version_content_hash=version.content_hash,
        canonical_data=canonical_data,
        format=request.format,
        engine_id=version.engine_id,
        canonical_options=canonical_options,
    )

    cached = await _cache_lookup(db, content)
    digest = hashing.data_hash(canonical_data)
    if cached is not None:
        render_id = await _insert_render(
            db,
            account_id=account_id,
            api_key_id=api_key_id,
            version=version,
            request=request,
            content_hash=content,
            data_hash=digest,
            batch_id=batch_id,
            item_index=item_index,
            cached_artifact=str(cached["id"]),
            page_count=cached["page_count"],
        )
        return PreparedRender(
            id=render_id,
            status="succeeded",
            cache_hit=True,
            version=version,
            content_hash=content,
            canonical_data=canonical_data,
        )

    # Payloads never enter the database; the runner reads them by hash.
    await storage.put(data_key(digest.hex()), canonical_data)

    render_id = await _insert_render(
        db,
        account_id=account_id,
        api_key_id=api_key_id,
        version=version,
        request=request,
        content_hash=content,
        data_hash=digest,
        batch_id=batch_id,
        item_index=item_index,
    )
    await db.execute("select pg_notify('catalog_jobs', '')")
    return PreparedRender(
        id=render_id,
        status="queued",
        cache_hit=False,
        version=version,
        content_hash=content,
        canonical_data=canonical_data,
    )


async def wait_for(db: Database, render_id: str, timeout: float) -> asyncpg.Record | None:
    """Poll until terminal. Returns None on timeout."""
    import asyncio

    deadline = asyncio.get_running_loop().time() + timeout
    delay = 0.01
    while True:
        row = await fetch(db, render_id)
        if row is None:
            raise CatalogError("not-found", f"render {render_id} not found")
        if row["status"] in ("succeeded", "failed", "canceled"):
            return row
        if asyncio.get_running_loop().time() >= deadline:
            return None
        await asyncio.sleep(delay)
        delay = min(delay * 2, 0.2)


async def fetch(db: Database, render_id: str) -> asyncpg.Record | None:
    return await db.fetchrow(
        """
        select r.*, t.namespace, t.slug, v.version as version,
               a.sha256 as artifact_sha256, a.size_bytes as artifact_bytes,
               a.content_type as artifact_content_type, a.page_count as artifact_page_count
          from renders r
          join template_versions v on v.id = r.template_version_id
          join templates t on t.id = v.template_id
          left join artifacts a on a.id = r.artifact_id
         where r.id = $1
        """,
        render_id,
    )


def to_public(row: asyncpg.Record, *, settings: Settings, base_url: str) -> dict[str, Any]:
    artifact = None
    if row["artifact_sha256"] is not None:
        digest = bytes(row["artifact_sha256"]).hex()
        exp = _expiry(settings)
        signature = hashing.sign_artifact(_secret(settings), digest, exp)
        artifact = {
            "url": f"{base_url}/v1/artifacts/{digest}?exp={exp}&sig={signature}",
            "sha256": digest,
            "bytes": row["artifact_bytes"],
            "content_type": row["artifact_content_type"],
            "page_count": row["artifact_page_count"],
        }

    payload: dict[str, Any] = {
        "id": str(row["id"]),
        "status": row["status"],
        "template": f"{row['namespace']}/{row['slug']}",
        "version": row["version"],
        "format": row["format"],
        "cache_hit": row["cache_hit"],
    }
    if artifact is not None:
        payload["artifact"] = artifact
    if row["page_count"] is not None:
        payload["page_count"] = row["page_count"]
    if row["duration_ms"] is not None:
        payload["duration_ms"] = row["duration_ms"]
    if row["error"] is not None:
        payload["error"] = json.loads(row["error"])
    return payload


def _secret(settings: Settings) -> bytes:
    raw = settings.signing_secret or "dev-signing-secret"
    return raw.encode()


def _expiry(settings: Settings) -> int:
    import time

    return int(time.time()) + 600


async def _cache_lookup(db: Database, content_hash: str) -> asyncpg.Record | None:
    return await db.fetchrow(
        """
        select a.id, a.sha256, a.storage_key, a.content_type, a.size_bytes, a.page_count
          from render_cache rc
          join artifacts a on a.id = rc.artifact_id
         where rc.content_hash = $1
        """,
        bytes.fromhex(content_hash.removeprefix("sha256:")),
    )


async def _insert_render(
    db: Database,
    *,
    account_id: str,
    api_key_id: str | None,
    version: repository.VersionRecord,
    request: RenderRequest,
    content_hash: str,
    data_hash: bytes,
    batch_id: str | None,
    item_index: int | None,
    cached_artifact: str | None = None,
    page_count: int | None = None,
) -> str:
    render_id = uuid7()
    await db.execute(
        """
        insert into renders (
          id, account_id, batch_id, item_index, template_version_id, api_key_id,
          format, options, data_hash, content_hash, status, artifact_id,
          page_count, cache_hit, finished_at
        )
        values ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,
                case when $11::text = 'succeeded' then now() else null end)
        """,
        render_id,
        account_id,
        batch_id,
        item_index,
        version.id,
        api_key_id,
        request.format,
        json.dumps(request.options or {}),
        data_hash,
        bytes.fromhex(content_hash.removeprefix("sha256:")),
        "succeeded" if cached_artifact else "queued",
        cached_artifact,
        page_count,
        bool(cached_artifact),
    )
    if cached_artifact:
        await db.execute(
            """
            insert into usage_events (id, account_id, kind, ref_id, meta)
            values ($1, $2, 'render', $3, $4)
            """,
            uuid7(),
            account_id,
            render_id,
            json.dumps({"cache_hit": True}),
        )
    return str(render_id)


__all__ = [
    "FieldError",
    "PreparedRender",
    "RenderRequest",
    "fetch",
    "prepare",
    "split_template",
    "to_public",
    "version_ref",
    "wait_for",
]


async def prepare_batch(
    db: Database,
    storage: Storage,
    settings: Settings,
    *,
    account_id: str,
    api_key_id: str | None,
    request: RenderRequest,
    items: list[dict[str, Any]],
) -> tuple[str, list[PreparedRender]]:
    if not items:
        raise CatalogError("bad-request", "items must not be empty")
    if len(items) > settings.max_batch_items:
        raise CatalogError(
            "payload-too-large",
            f"batch has {len(items)} items, limit is {settings.max_batch_items}",
        )

    namespace, slug = split_template(request.template)
    version = await repository.resolve(
        db, namespace=namespace, slug=slug, version=request.version, channel=request.channel
    )

    errors: list[FieldError] = []
    for index, item in enumerate(items):
        for error in repository.validation_errors(version.schema, item.get("data", {})):
            errors.append(
                FieldError(
                    pointer=f"/items/{index}{error.pointer if error.pointer != '/' else ''}",
                    keyword=error.keyword,
                    message=error.message,
                )
            )
    if errors:
        count = len(errors)
        detail = f"{count} field{'s are' if count != 1 else ' is'} invalid"
        raise CatalogError("schema-invalid", detail, errors=errors)

    batch_id = str(uuid7())
    await db.execute(
        """
        insert into batches (id, account_id, template_version_id, api_key_id, format, options, total)
        values ($1, $2, $3, $4, $5, $6, $7)
        """,
        batch_id,
        account_id,
        version.id,
        api_key_id,
        request.format,
        json.dumps(request.options or {}),
        len(items),
    )

    prepared: list[PreparedRender] = []
    for index, item in enumerate(items):
        prepared.append(
            await prepare(
                db,
                storage,
                settings,
                account_id=account_id,
                api_key_id=api_key_id,
                request=RenderRequest(
                    template=request.template,
                    version=version.version,
                    format=request.format,
                    data=item.get("data", {}),
                    options=request.options,
                ),
                batch_id=batch_id,
                item_index=index,
            )
        )
    return batch_id, prepared


async def fetch_batch(db: Database, batch_id: str) -> asyncpg.Record | None:
    return await db.fetchrow(
        """
        select b.*, t.namespace, t.slug, v.version as version
          from batches b
          join template_versions v on v.id = b.template_version_id
          join templates t on t.id = v.template_id
         where b.id = $1
        """,
        batch_id,
    )


async def batch_items(db: Database, batch_id: str) -> list[asyncpg.Record]:
    return await db.fetch(
        """
        select r.*, t.namespace, t.slug, v.version as version,
               a.sha256 as artifact_sha256, a.size_bytes as artifact_bytes,
               a.content_type as artifact_content_type, a.page_count as artifact_page_count
          from renders r
          join template_versions v on v.id = r.template_version_id
          join templates t on t.id = v.template_id
          left join artifacts a on a.id = r.artifact_id
         where r.batch_id = $1
         order by r.item_index
        """,
        batch_id,
    )


async def to_public_batch(
    db: Database, batch_id: str, *, settings: Settings, base_url: str
) -> dict[str, Any]:
    batch = await fetch_batch(db, batch_id)
    if batch is None:
        raise CatalogError("not-found", f"batch {batch_id} not found")

    rows = await batch_items(db, batch_id)
    succeeded = sum(1 for row in rows if row["status"] == "succeeded")
    failed = sum(1 for row in rows if row["status"] in ("failed", "canceled"))
    pending = len(rows) - succeeded - failed

    if pending == 0 and batch["status"] != "completed":
        await db.execute(
            "update batches set status = 'completed', succeeded = $2, failed = $3, finished_at = now() where id = $1",
            batch_id,
            succeeded,
            failed,
        )
    elif pending and batch["status"] == "queued":
        await db.execute("update batches set status = 'running' where id = $1", batch_id)

    status = "completed" if pending == 0 else ("running" if succeeded or failed else "queued")

    payload: dict[str, Any] = {
        "id": batch_id,
        "status": status,
        "template": f"{batch['namespace']}/{batch['slug']}",
        "version": batch["version"],
        "format": batch["format"],
        "total": len(rows),
        "succeeded": succeeded,
        "failed": failed,
        "pending": pending,
        "items": [to_public(row, settings=settings, base_url=base_url) for row in rows],
    }
    if pending == 0 and succeeded:
        payload["archive"] = {
            "url": f"{base_url}/v1/renders/batch/{batch_id}/archive",
        }
    return payload
