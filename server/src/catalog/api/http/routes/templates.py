"""Template reads and writes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from catalog.adapters.engine.typst import TypstEngine
from catalog.api.http.deps import DatabaseDep, PrincipalDep, SettingsDep, StorageDep
from catalog.core.errors import CatalogError
from catalog.domain.registry import channels as channel_resolver
from catalog.domain.registry import repository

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
    engine = TypstEngine(version=settings.engine)

    record, checks = await repository.publish_checked(
        db,
        storage,
        account_id=principal.account_id,
        namespace=namespace,
        slug=slug,
        files=package,
        engine=engine,
        package_path=settings.package_path,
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
    return await repository.yank_version(db, namespace, slug, version)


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
    return await repository.patch_template(
        db,
        namespace,
        slug,
        title=body.title,
        description=body.description,
        tags=body.tags,
        license=body.license,
    )


@router.delete("/{namespace}/{slug}")
async def delete_template(
    namespace: str, slug: str, principal: PrincipalDep, db: DatabaseDep
) -> dict[str, Any]:
    principal.require("templates:write")
    return await repository.delete_template(db, namespace, slug)
