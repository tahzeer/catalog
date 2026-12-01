"""Preview a candidate package."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from catalog.api.http.deps import (
    DatabaseDep,
    PrincipalDep,
    SettingsDep,
    StorageDep,
)
from catalog.domain.renders import preview

router = APIRouter(prefix="/v1", tags=["preview"])


class PreviewBody(BaseModel):
    template: str
    version: str | None = None
    data: dict[str, Any]
    files: dict[str, str] = Field(default_factory=dict)


@router.post("/preview")
async def create_preview(
    body: PreviewBody,
    principal: PrincipalDep,
    db: DatabaseDep,
    storage: StorageDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    principal.require("render")
    return await preview.preview_svg(
        db,
        storage,
        settings,
        template=body.template,
        version=body.version,
        data=body.data,
        files={path: content.encode("utf-8") for path, content in body.files.items()},
    )
