"""Template reads and writes."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from catalog.adapters.engine.base import CompileError, CompileInput
from catalog.adapters.engine.typst import TypstEngine
from catalog.api.http.deps import DatabaseDep, PrincipalDep, SettingsDep, StorageDep
from catalog.core.canonical import canonical_bytes
from catalog.core.errors import CatalogError, FieldError
from catalog.domain.registry import channels as channel_resolver
from catalog.domain.registry import repository, semver

router = APIRouter(prefix="/v1/templates", tags=["templates"])

TEXT_SUFFIXES = {".typ", ".json", ".md", ".txt", ".toml", ".yaml", ".yml"}


@router.get("")
async def list_templates(db: DatabaseDep, q: str | None = None, limit: int = 50) -> dict[str, Any]:
    data = await repository.list_templates(db, query=q, limit=min(limit, 200))
    return {"data": data, "next_cursor": None}


@router.get("/{namespace}/{slug}")
async def get_template(namespace: str, slug: str, db: DatabaseDep) -> dict[str, Any]:
    row = await db.fetchrow(
        """
        select id, namespace, slug, title, description, tags, license, updated_at
          from templates
         where namespace = $1 and slug = $2 and deleted_at is null
        """,
        namespace,
        slug,
    )
    if row is None:
        raise CatalogError("not-found", f"template {namespace}/{slug} not found")

    versions = await db.fetch(
        """
        select version, status, published_at, yanked_at, content_hash, engine_id
          from template_versions
         where template_id = $1 and status in ('published','yanked')
         order by published_at desc nulls last
        """,
        row["id"],
    )
    resolved = channel_resolver.resolve(
        [item["version"] for item in versions if item["status"] == "published"]
    )
    return {
        "namespace": row["namespace"],
        "slug": row["slug"],
        "title": row["title"],
        "description": row["description"],
        "tags": list(row["tags"]),
        "license": row["license"],
        "updated_at": row["updated_at"].isoformat(),
        "channels": resolved,
        "versions": [
            {
                "version": item["version"],
                "status": item["status"],
                "published_at": item["published_at"].isoformat() if item["published_at"] else None,
                "engine": item["engine_id"],
                "content_hash": "sha256:" + bytes(item["content_hash"]).hex(),
            }
            for item in versions
        ],
    }


@router.get("/{namespace}/{slug}/versions/{version}")
async def get_version(namespace: str, slug: str, version: str, db: DatabaseDep) -> dict[str, Any]:
    record = await repository.resolve(db, namespace=namespace, slug=slug, version=version)
    return {
        "namespace": record.namespace,
        "slug": record.slug,
        "version": record.version,
        "engine": record.engine_id,
        "content_hash": "sha256:" + record.content_hash.hex(),
        "manifest": record.manifest,
        "sample": record.sample_data,
    }


@router.get("/{namespace}/{slug}/versions/{version}/schema")
async def get_schema(namespace: str, slug: str, version: str, db: DatabaseDep) -> JSONResponse:
    record = await repository.resolve(db, namespace=namespace, slug=slug, version=version)
    return JSONResponse(
        record.schema,
        media_type="application/schema+json",
        headers={"ETag": f'"{record.content_hash.hex()}"'},
    )


async def _text_files(record: Any, storage: Any) -> dict[str, Any]:
    package = await repository.load_files(storage, record)
    files: dict[str, str] = {}
    for path, blob in package.items():
        if path.startswith(".") or "/." in path:
            continue
        suffix = "." + path.rsplit(".", 1)[-1] if "." in path else ""
        if suffix.lower() in TEXT_SUFFIXES or "/" not in path:
            try:
                files[path] = blob.decode("utf-8")
            except UnicodeDecodeError:
                continue
    return {"files": files, "entry": record.entry_file}


@router.get("/{namespace}/{slug}/files")
async def get_template_files(
    namespace: str, slug: str, db: DatabaseDep, storage: StorageDep
) -> dict[str, Any]:
    record = await repository.resolve(
        db, namespace=namespace, slug=slug, version=None, channel="stable"
    )
    return await _text_files(record, storage)


@router.get("/{namespace}/{slug}/versions/{version}/files")
async def get_files(
    namespace: str, slug: str, version: str, db: DatabaseDep, storage: StorageDep
) -> dict[str, Any]:
    record = await repository.resolve(db, namespace=namespace, slug=slug, version=version)
    return await _text_files(record, storage)


class PublishBody(BaseModel):
    files: dict[str, str] = Field(description="path to text content")
    changelog: str = ""


@router.post("/{namespace}/{slug}/versions", status_code=201)
async def publish_version(
    namespace: str,
    slug: str,
    body: PublishBody,
    principal: PrincipalDep,
    db: DatabaseDep,
    storage: StorageDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    principal.require("templates:write")
    package = {path: content.encode("utf-8") for path, content in body.files.items()}

    missing = [
        name for name in ("catalog.json", "schema.json", "sample.json") if name not in package
    ]
    if missing:
        raise CatalogError("bad-request", f"missing required files: {', '.join(missing)}")

    manifest = json.loads(package["catalog.json"])
    schema = json.loads(package["schema.json"])
    sample = json.loads(package["sample.json"])
    version = str(manifest.get("version", ""))
    if not semver.is_valid(version):
        raise CatalogError("bad-request", f"manifest version is not semver: {version!r}")
    entry = str(manifest.get("entry", "main.typ"))

    from jsonschema import Draft202012Validator

    try:
        Draft202012Validator.check_schema(schema)
    except Exception as exc:
        raise CatalogError("schema-invalid", f"schema is invalid: {exc}") from exc

    errors = repository.validation_errors(schema, sample)
    if errors:
        raise CatalogError("schema-invalid", "sample does not match the schema", errors=errors)

    checks: list[dict[str, Any]] = [
        {"name": "schema_valid", "ok": True},
        {"name": "sample_valid", "ok": True},
    ]

    import shutil
    import tempfile
    from pathlib import Path

    workdir = Path(tempfile.mkdtemp(prefix="catalog-publish-"))
    try:
        for relative, blob in package.items():
            target = workdir / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(blob)
        engine = TypstEngine(version=settings.engine)
        try:
            await engine.compile(
                CompileInput(
                    root=workdir,
                    entry=entry,
                    data_json=canonical_bytes(sample),
                    format="pdf",
                    package_path=settings.package_path,
                )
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
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    checks.append({"name": "compiles", "ok": True})

    record = await repository.publish_files(
        db,
        storage,
        account_id=principal.account_id,
        namespace=namespace,
        slug=slug,
        files=package,
        engine_id=engine.id(),
        changelog=body.changelog,
    )

    return {
        "version": record.version,
        "content_hash": "sha256:" + record.content_hash.hex(),
        "status": "published",
        "checks": checks,
    }


@router.post("/{namespace}/{slug}/versions/{version}/yank")
async def yank_version(
    namespace: str,
    slug: str,
    version: str,
    principal: PrincipalDep,
    db: DatabaseDep,
) -> dict[str, Any]:
    principal.require("templates:write")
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


class PatchBody(BaseModel):
    title: str | None = None
    description: str | None = None
    tags: list[str] | None = None
    license: str | None = None


@router.patch("/{namespace}/{slug}")
async def patch_template(
    namespace: str,
    slug: str,
    body: PatchBody,
    principal: PrincipalDep,
    db: DatabaseDep,
) -> dict[str, Any]:
    principal.require("templates:write")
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
        body.title,
        body.description,
        body.tags,
        body.license,
    )
    return {"namespace": namespace, "slug": slug, "updated": True}


@router.delete("/{namespace}/{slug}")
async def delete_template(
    namespace: str, slug: str, principal: PrincipalDep, db: DatabaseDep
) -> dict[str, Any]:
    principal.require("templates:write")
    result = await db.execute(
        "update templates set deleted_at = now() where namespace = $1 and slug = $2 and deleted_at is null",
        namespace,
        slug,
    )
    if result.endswith(" 0"):
        raise CatalogError("not-found", f"template {namespace}/{slug} not found")
    return {"namespace": namespace, "slug": slug, "deleted": True}
