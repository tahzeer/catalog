"""Registry reads and writes."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import asyncpg

from catalog.adapters.engine.base import CompileError, Engine
from catalog.adapters.storage.base import Storage, blob_prefix, source_key
from catalog.core.canonical import canonical_bytes
from catalog.core.errors import CatalogError, FieldError
from catalog.core.ids import uuid7
from catalog.db import Database
from catalog.domain.compile import compile_files
from catalog.domain.registry import channels as channel_resolver
from catalog.domain.registry import semver

_REQUIRED_FILES = ("catalog.json", "schema.json", "sample.json")


@dataclass(frozen=True)
class VersionRecord:
    id: str
    template_id: str
    namespace: str
    slug: str
    version: str
    status: str
    entry_file: str
    engine_id: str
    content_hash: bytes
    blob_key: str
    schema: dict
    sample_data: dict
    manifest: dict


def tree_hash(files: dict[str, bytes]) -> bytes:
    """Hash of a template tree, independent of filesystem order."""
    digest = hashlib.sha256()
    digest.update(b"catalog/tree/v1")
    for path in sorted(files):
        digest.update(len(path).to_bytes(4, "big"))
        digest.update(path.encode("utf-8"))
        digest.update(hashlib.sha256(files[path]).digest())
    return digest.digest()


def source_zip(files: dict[str, bytes]) -> bytes:
    """Deterministic archive: sorted entries, fixed timestamps."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(files):
            info = zipfile.ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, files[path])
    return buffer.getvalue()


def read_tree(root: Path) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise CatalogError("bad-request", f"symlinks are not allowed: {path.name}")
        if not path.is_file():
            continue
        relative = path.relative_to(root).as_posix()
        files[relative] = path.read_bytes()
    return files


async def publish(
    db: Database,
    storage: Storage,
    *,
    account_id: str,
    namespace: str,
    slug: str,
    directory: Path,
    engine_id: str,
    changelog: str = "",
) -> VersionRecord:
    """Store a template directory and publish it."""
    return await publish_files(
        db,
        storage,
        account_id=account_id,
        namespace=namespace,
        slug=slug,
        files=read_tree(directory),
        engine_id=engine_id,
        changelog=changelog,
    )


async def publish_files(
    db: Database,
    storage: Storage,
    *,
    account_id: str,
    namespace: str,
    slug: str,
    files: dict[str, bytes],
    engine_id: str,
    changelog: str = "",
) -> VersionRecord:
    """Store an in-memory package and publish it."""
    missing = [name for name in _REQUIRED_FILES if name not in files]
    if missing:
        raise CatalogError("bad-request", f"missing required files: {', '.join(missing)}")

    manifest = json.loads(files["catalog.json"])
    schema = json.loads(files["schema.json"])
    sample = json.loads(files["sample.json"])
    version = str(manifest.get("version", ""))
    if not semver.is_valid(version):
        raise CatalogError("bad-request", f"manifest version is not semver: {version!r}")

    entry = str(manifest.get("entry", "main.typ"))
    if entry not in files:
        raise CatalogError("bad-request", f"entry file missing from package: {entry}")

    content_hash = tree_hash(files)
    blob_key = blob_prefix("sha256:" + content_hash.hex())
    for path, data in files.items():
        await storage.put(f"{blob_key}/{path}", data)

    archive = source_zip(files)
    archive_sha = hashlib.sha256(archive).hexdigest()
    await storage.put(source_key(archive_sha), archive)

    async with db.acquire() as connection, connection.transaction():
        template_id = await connection.fetchval(
            """
                insert into templates (id, account_id, namespace, slug, title, description, tags, license)
                values ($1, $2, $3, $4, $5, $6, $7, $8)
                on conflict (namespace, slug) do update set updated_at = now()
                returning id
                """,
            uuid7(),
            account_id,
            namespace,
            slug,
            str(manifest.get("title", slug)),
            str(manifest.get("description", "")),
            list(manifest.get("tags", [])),
            str(manifest.get("license", "MIT")),
        )

        version_id = await connection.fetchval(
            """
                insert into template_versions (
                  id, template_id, version, status, manifest, schema, sample_data,
                  changelog, entry_file, engine_id, content_hash, blob_key,
                  source_zip_key, source_zip_sha256, published_at
                )
                values ($1,$2,$3,'published',$4,$5,$6,$7,$8,$9,$10,$11,$12,$13, now())
                on conflict (template_id, version) do nothing
                returning id
                """,
            uuid7(),
            template_id,
            version,
            json.dumps(manifest),
            json.dumps(schema),
            json.dumps(sample),
            str(manifest.get("changelog", "")),
            entry,
            engine_id,
            content_hash,
            blob_key,
            source_key(archive_sha),
            bytes.fromhex(archive_sha),
        )
        if version_id is None:
            raise CatalogError("conflict", f"version {version} already exists", instance=slug)

        published = await connection.fetch(
            "select version from template_versions where template_id = $1 and status = 'published'",
            template_id,
        )
        resolved = channel_resolver.resolve([row["version"] for row in published])
        for channel, target in resolved.items():
            if target != version:
                continue
            await connection.execute(
                """
                    insert into template_channels (template_id, channel, version_id)
                    values ($1, $2, $3)
                    on conflict (template_id, channel) do update
                      set version_id = excluded.version_id, updated_at = now()
                    """,
                template_id,
                channel,
                version_id,
            )

    return VersionRecord(
        id=str(version_id),
        template_id=str(template_id),
        namespace=namespace,
        slug=slug,
        version=version,
        status="published",
        entry_file=entry,
        engine_id=engine_id,
        content_hash=content_hash,
        blob_key=blob_key,
        schema=schema,
        sample_data=sample,
        manifest=manifest,
    )


async def publish_checked(
    db: Database,
    storage: Storage,
    *,
    account_id: str,
    namespace: str,
    slug: str,
    files: dict[str, bytes],
    engine: Engine,
    package_path: Path | None,
    changelog: str = "",
) -> tuple[VersionRecord, list[dict[str, Any]]]:
    """Validate and compile a package, then publish it."""
    missing = [name for name in _REQUIRED_FILES if name not in files]
    if missing:
        raise CatalogError("bad-request", f"missing required files: {', '.join(missing)}")

    manifest = json.loads(files["catalog.json"])
    schema = json.loads(files["schema.json"])
    sample = json.loads(files["sample.json"])
    version = str(manifest.get("version", ""))
    if not semver.is_valid(version):
        raise CatalogError("bad-request", f"manifest version is not semver: {version!r}")
    entry = str(manifest.get("entry", "main.typ"))

    from jsonschema import Draft202012Validator

    try:
        Draft202012Validator.check_schema(schema)
    except Exception as exc:
        raise CatalogError("schema-invalid", f"schema is invalid: {exc}") from exc

    errors = validation_errors(schema, sample)
    if errors:
        raise CatalogError("schema-invalid", "sample does not match the schema", errors=errors)

    checks: list[dict[str, Any]] = [
        {"name": "schema_valid", "ok": True},
        {"name": "sample_valid", "ok": True},
    ]

    try:
        await compile_files(
            engine,
            files,
            entry=entry,
            data_json=canonical_bytes(sample),
            format="pdf",
            package_path=package_path,
            prefix="catalog-publish-",
        )
    except CompileError as exc:
        raise CatalogError(
            "compile-failed",
            "template does not compile",
            errors=[
                FieldError(
                    pointer=item.file or entry,
                    keyword="compile",
                    message=f"line {item.line or '?'}: {item.message}",
                )
                for item in exc.diagnostics
            ],
        ) from exc
    checks.append({"name": "compiles", "ok": True})

    record = await publish_files(
        db,
        storage,
        account_id=account_id,
        namespace=namespace,
        slug=slug,
        files=files,
        engine_id=engine.id(),
        changelog=changelog,
    )
    return record, checks


async def yank_version(db: Database, namespace: str, slug: str, version: str) -> dict[str, Any]:
    row = await db.fetchrow(
        """
        select v.id, v.template_id, v.status
          from template_versions v
          join templates t on t.id = v.template_id
         where t.namespace = $1 and t.slug = $2 and v.version = $3
        """,
        namespace,
        slug,
        version,
    )
    if row is None:
        raise CatalogError("not-found", f"{namespace}/{slug}@{version} not found")

    await db.execute(
        "update template_versions set status = 'yanked', yanked_at = now() where id = $1",
        row["id"],
    )
    await db.execute(
        "delete from template_channels where template_id = $1 and version_id = $2",
        row["template_id"],
        row["id"],
    )

    remaining = await db.fetch(
        "select version from template_versions where template_id = $1 and status = 'published'",
        row["template_id"],
    )
    resolved = channel_resolver.resolve([item["version"] for item in remaining])
    for channel, target in resolved.items():
        if target is None:
            continue
        await db.execute(
            """
            insert into template_channels (template_id, channel, version_id)
            select $1, $2, id from template_versions
             where template_id = $1 and version = $3
            on conflict (template_id, channel) do update
              set version_id = excluded.version_id, updated_at = now()
            """,
            row["template_id"],
            channel,
            target,
        )
    return {"version": version, "status": "yanked", "channels": resolved}


async def patch_template(
    db: Database,
    namespace: str,
    slug: str,
    *,
    title: str | None = None,
    description: str | None = None,
    tags: list[str] | None = None,
    license: str | None = None,
) -> dict[str, Any]:
    row = await db.fetchrow(
        "select id from templates where namespace = $1 and slug = $2 and deleted_at is null",
        namespace,
        slug,
    )
    if row is None:
        raise CatalogError("not-found", f"template {namespace}/{slug} not found")

    await db.execute(
        """
        update templates
           set title = coalesce($2, title),
               description = coalesce($3, description),
               tags = coalesce($4, tags),
               license = coalesce($5, license),
               updated_at = now()
         where id = $1
        """,
        row["id"],
        title,
        description,
        tags,
        license,
    )
    return {"namespace": namespace, "slug": slug, "updated": True}


async def delete_template(db: Database, namespace: str, slug: str) -> dict[str, Any]:
    result = await db.execute(
        "update templates set deleted_at = now() where namespace = $1 and slug = $2 and deleted_at is null",
        namespace,
        slug,
    )
    if result.endswith(" 0"):
        raise CatalogError("not-found", f"template {namespace}/{slug} not found")
    return {"namespace": namespace, "slug": slug, "deleted": True}


async def resolve(
    db: Database,
    *,
    namespace: str,
    slug: str,
    version: str | None = None,
    channel: str | None = None,
) -> VersionRecord:
    if (version is None) == (channel is None):
        raise CatalogError("bad-request", "exactly one of version or channel is required")

    row = await _fetch_version(db, namespace, slug, version=version, channel=channel)
    if row is None:
        label = version or channel
        raise CatalogError("not-found", f"template {namespace}/{slug}@{label} not found")

    status = row["status"]
    if status == "yanked" and version is not None:
        raise CatalogError("version-yanked", f"version {version} is yanked")
    if status != "published":
        raise CatalogError(
            "not-found", f"template {namespace}/{slug}@{version or channel} not found"
        )

    return VersionRecord(
        id=str(row["id"]),
        template_id=str(row["template_id"]),
        namespace=row["namespace"],
        slug=row["slug"],
        version=row["version"],
        status=status,
        entry_file=row["entry_file"],
        engine_id=row["engine_id"],
        content_hash=bytes(row["content_hash"]),
        blob_key=row["blob_key"],
        schema=json.loads(row["schema"]),
        sample_data=json.loads(row["sample_data"]),
        manifest=json.loads(row["manifest"]),
    )


async def _fetch_version(
    db: Database,
    namespace: str,
    slug: str,
    *,
    version: str | None,
    channel: str | None,
) -> asyncpg.Record | None:
    base = """
        select v.*, t.namespace, t.slug
          from template_versions v
          join templates t on t.id = v.template_id
    """
    if version is not None:
        return await db.fetchrow(
            base + " where t.namespace = $1 and t.slug = $2 and v.version = $3",
            namespace,
            slug,
            version,
        )
    return await db.fetchrow(
        base
        + """
          join template_channels c
            on c.version_id = v.id and c.template_id = t.id and c.channel = $3
         where t.namespace = $1 and t.slug = $2
        """,
        namespace,
        slug,
        channel,
    )


async def load_files(storage: Storage, record: VersionRecord) -> dict[str, bytes]:
    head = record.blob_key.rstrip("/") + "/"
    keys = await storage.list(record.blob_key)
    return {key[len(head) :]: await storage.get(key) for key in sorted(keys)}


async def list_templates(db: Database, *, query: str | None = None, limit: int = 50) -> list[dict]:
    rows = await db.fetch(
        """
        select t.id, t.namespace, t.slug, t.title, t.description, t.tags, t.license, t.updated_at
          from templates t
         where t.deleted_at is null
           and ($1::text is null or t.title ilike '%' || $1 || '%')
         order by t.updated_at desc
         limit $2
        """,
        query,
        limit,
    )
    if not rows:
        return []

    ids = [row["id"] for row in rows]
    versions = await db.fetch(
        """
        select template_id, version from template_versions
         where template_id = any($1::uuid[]) and status = 'published'
        """,
        ids,
    )
    by_template: dict[str, list[str]] = {}
    for row in versions:
        by_template.setdefault(str(row["template_id"]), []).append(row["version"])

    out: list[dict] = []
    for row in rows:
        resolved = channel_resolver.resolve(by_template.get(str(row["id"]), []))
        out.append(
            {
                "namespace": row["namespace"],
                "slug": row["slug"],
                "title": row["title"],
                "description": row["description"],
                "tags": list(row["tags"]),
                "license": row["license"],
                "latest": resolved["latest"],
                "stable": resolved["stable"],
                "updated_at": row["updated_at"].isoformat(),
            }
        )
    return out


def validation_errors(schema: dict, data: Any) -> list[FieldError]:
    from jsonschema import Draft202012Validator

    validator = Draft202012Validator(schema)
    errors: list[FieldError] = []
    for error in sorted(validator.iter_errors(data), key=lambda item: list(item.path)):
        pointer = "/" + "/".join(str(part) for part in error.path) if error.path else "/"
        errors.append(
            FieldError(
                pointer=pointer,
                keyword=str(error.validator or "invalid"),
                message=error.message,
            )
        )
    return errors


__all__ = [
    "VersionRecord",
    "delete_template",
    "list_templates",
    "load_files",
    "patch_template",
    "publish",
    "publish_checked",
    "read_tree",
    "resolve",
    "source_zip",
    "tree_hash",
    "validation_errors",
    "yank_version",
]
