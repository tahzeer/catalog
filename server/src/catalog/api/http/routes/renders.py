"""Render and batch endpoints."""

from __future__ import annotations

import asyncio
import os
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from catalog.api.http.deps import (
    DatabaseDep,
    PrincipalDep,
    SettingsDep,
    StorageDep,
    base_url,
    wait_budget,
)
from catalog.core.errors import CatalogError
from catalog.domain.renders import service

router = APIRouter(prefix="/v1", tags=["renders"])


class RenderBody(BaseModel):
    template: str
    version: str | None = None
    channel: str | None = None
    format: Literal["pdf", "svg", "png"] = "pdf"
    data: dict[str, Any]
    options: dict[str, Any] = Field(default_factory=dict)


class BatchItem(BaseModel):
    data: dict[str, Any]


class BatchBody(BaseModel):
    template: str
    version: str | None = None
    channel: str | None = None
    format: Literal["pdf", "svg", "png"] = "pdf"
    options: dict[str, Any] = Field(default_factory=dict)
    items: list[BatchItem]


@router.post("/renders/batch")
async def create_batch(
    body: BatchBody,
    request: Request,
    response: Response,
    principal: PrincipalDep,
    db: DatabaseDep,
    storage: StorageDep,
    settings: SettingsDep,
):  # type: ignore[no-untyped-def]
    principal.require("render")

    batch_id, prepared = await service.prepare_batch(
        db,
        storage,
        settings,
        account_id=principal.account_id,
        api_key_id=principal.key_id,
        request=service.RenderRequest(
            template=body.template,
            version=body.version,
            channel=body.channel,
            format=body.format,
            options=body.options,
        ),
        items=[item.model_dump() for item in body.items],
    )

    budget = wait_budget(request, settings)
    pending = [item.id for item in prepared if not item.cache_hit]
    if pending and budget > 0:
        await asyncio.gather(
            *(service.wait_for(db, item_id, budget) for item_id in pending),
            return_exceptions=True,
        )

    payload = await service.to_public_batch(
        db, batch_id, settings=settings, base_url=base_url(request, settings)
    )
    if payload["pending"]:
        response.status_code = 202
        return JSONResponse(
            payload,
            headers={
                "Location": f"/v1/renders/batch/{batch_id}",
                "Retry-After": "1",
            },
        )
    return payload


@router.get("/renders/batch/{batch_id}")
async def get_batch(
    batch_id: str,
    request: Request,
    principal: PrincipalDep,
    db: DatabaseDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    principal.require("render")
    batch = await service.fetch_batch(db, batch_id)
    if batch is None or str(batch["account_id"]) != principal.account_id:
        raise CatalogError("not-found", f"batch {batch_id} not found")
    return await service.to_public_batch(
        db, batch_id, settings=settings, base_url=base_url(request, settings)
    )


@router.get("/renders/batch/{batch_id}/archive")
async def get_batch_archive(
    batch_id: str,
    principal: PrincipalDep,
    db: DatabaseDep,
    storage: StorageDep,
) -> FileResponse:
    principal.require("render")
    batch = await service.fetch_batch(db, batch_id)
    if batch is None or str(batch["account_id"]) != principal.account_id:
        raise CatalogError("not-found", f"batch {batch_id} not found")

    rows = await service.batch_items(db, batch_id)
    ready = [row for row in rows if row["artifact_sha256"] is not None]
    if not ready:
        raise CatalogError("not-found", "batch has no finished artifacts")

    descriptor, name = tempfile.mkstemp(suffix=".zip")
    os.close(descriptor)
    path = Path(name)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for row in ready:
            digest = bytes(row["artifact_sha256"]).hex()
            key = f"artifacts/{digest}"
            try:
                data = await storage.get(key)
            except FileNotFoundError:
                continue
            archive.writestr(f"{row['item_index']:04d}-{digest[:12]}", data)

    return FileResponse(
        path,
        media_type="application/zip",
        filename=f"batch-{batch_id}.zip",
        background=BackgroundTask(path.unlink, missing_ok=True),
    )


@router.post("/renders")
async def create_render(
    body: RenderBody,
    request: Request,
    response: Response,
    principal: PrincipalDep,
    db: DatabaseDep,
    storage: StorageDep,
    settings: SettingsDep,
):  # type: ignore[no-untyped-def]
    principal.require("render")

    prepared = await service.prepare(
        db,
        storage,
        settings,
        account_id=principal.account_id,
        api_key_id=principal.key_id,
        request=service.RenderRequest(
            template=body.template,
            version=body.version,
            channel=body.channel,
            format=body.format,
            data=body.data,
            options=body.options,
        ),
    )

    row = None
    if prepared.cache_hit:
        row = await service.fetch(db, prepared.id)
    elif (budget := wait_budget(request, settings)) > 0:
        row = await service.wait_for(db, prepared.id, budget)

    if row is None:
        response.status_code = 202
        return JSONResponse(
            {"id": prepared.id, "status": "queued"},
            headers={"Location": f"/v1/renders/{prepared.id}", "Retry-After": "1"},
        )

    return service.to_public(row, settings=settings, base_url=base_url(request, settings))


@router.get("/renders/{render_id}")
async def get_render(
    render_id: str,
    request: Request,
    principal: PrincipalDep,
    db: DatabaseDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    principal.require("render")
    row = await service.fetch(db, render_id)
    if row is None or str(row["account_id"]) != principal.account_id:
        raise CatalogError("not-found", f"render {render_id} not found")
    return service.to_public(row, settings=settings, base_url=base_url(request, settings))


@router.get("/renders")
async def list_renders(
    principal: PrincipalDep,
    db: DatabaseDep,
    limit: int = 50,
) -> dict[str, Any]:
    principal.require("render")
    rows = await db.fetch(
        """
        select id, status, format, cache_hit, page_count, created_at
          from renders
         where account_id = $1
         order by created_at desc
         limit $2
        """,
        principal.account_id,
        min(limit, 200),
    )
    return {
        "data": [
            {
                "id": str(row["id"]),
                "status": row["status"],
                "format": row["format"],
                "cache_hit": row["cache_hit"],
                "page_count": row["page_count"],
                "created_at": row["created_at"].isoformat(),
            }
            for row in rows
        ],
        "next_cursor": None,
    }
