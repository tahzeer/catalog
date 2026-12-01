"""Schema validation without rendering."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from catalog.api.http.deps import DatabaseDep
from catalog.domain.registry import repository
from catalog.domain.renders.service import split_template

router = APIRouter(prefix="/v1", tags=["validate"])


class ValidateBody(BaseModel):
    template: str
    version: str | None = None
    channel: str | None = None
    data: dict[str, Any]


@router.post("/validate")
async def validate(body: ValidateBody, db: DatabaseDep) -> dict[str, Any]:
    namespace, slug = split_template(body.template)
    version = await repository.resolve(
        db, namespace=namespace, slug=slug, version=body.version, channel=body.channel
    )
    errors = repository.validation_errors(version.schema, body.data)
    return {"valid": not errors, "errors": [error.model_dump() for error in errors]}
