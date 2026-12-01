"""Render endpoints."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from catalog.api.deps import (
    DatabaseDep,
    PrincipalDep,
    SettingsDep,
    StorageDep,
    base_url,
    wait_budget,
)
from catalog.errors import CatalogError
from catalog.renders import service

router = APIRouter(prefix="/v1", tags=["renders"])


class RenderBody(BaseModel):
    template: str
    version: str | None = None
    channel: str | None = None
    format: Literal["pdf", "svg", "png"] = "pdf"
    data: dict[str, Any]
    options: dict[str, Any] = Field(default_factory=dict)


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
