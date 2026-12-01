"""Template reads."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from catalog.api.http.deps import DatabaseDep
from catalog.domain.registry import repository

router = APIRouter(prefix="/v1/templates", tags=["templates"])


@router.get("")
async def list_templates(db: DatabaseDep, q: str | None = None, limit: int = 50) -> dict[str, Any]:
    data = await repository.list_templates(db, query=q, limit=min(limit, 200))
    return {"data": data, "next_cursor": None}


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
