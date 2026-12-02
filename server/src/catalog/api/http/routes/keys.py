"""Machine credentials."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from catalog.api.http.deps import DatabaseDep, PrincipalDep, SettingsDep, pepper
from catalog.core import auth
from catalog.core.errors import CatalogError

router = APIRouter(prefix="/v1/keys", tags=["keys"])


class KeyBody(BaseModel):
    name: str
    scopes: list[str] | None = None


@router.get("")
async def list_keys(principal: PrincipalDep, db: DatabaseDep) -> dict[str, Any]:
    principal.require("keys:write")
    rows = await db.fetch(
        """
        select id, name, prefix, scopes, created_at, last_used_at, revoked_at
          from api_keys
         where account_id = $1
         order by created_at desc
        """,
        principal.account_id,
    )
    return {
        "data": [
            {
                "id": str(row["id"]),
                "name": row["name"],
                "prefix": row["prefix"],
                "scopes": list(row["scopes"]),
                "created_at": row["created_at"].isoformat(),
                "last_used_at": row["last_used_at"].isoformat() if row["last_used_at"] else None,
                "revoked": row["revoked_at"] is not None,
            }
            for row in rows
        ]
    }


@router.post("", status_code=201)
async def create_key(
    body: KeyBody,
    principal: PrincipalDep,
    db: DatabaseDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    principal.require("keys:write")
    scopes = frozenset(body.scopes) if body.scopes else auth.DEFAULT_SCOPES
    unknown = scopes - auth.ALL_SCOPES
    if unknown:
        raise CatalogError("bad-request", f"unknown scopes: {', '.join(sorted(unknown))}")

    token, row = await auth.create_key(
        db,
        account_id=principal.account_id,
        name=body.name,
        pepper=pepper(settings),
        scopes=scopes,
    )
    return {
        "id": str(row["id"]),
        "name": row["name"],
        "prefix": row["prefix"],
        "scopes": list(row["scopes"]),
        "key": token,
    }


@router.delete("/{key_id}", status_code=204)
async def revoke_key(key_id: str, principal: PrincipalDep, db: DatabaseDep) -> None:
    principal.require("keys:write")
    result = await db.execute(
        """
        update api_keys set revoked_at = now()
         where id = $1 and account_id = $2 and revoked_at is null
        """,
        key_id,
        principal.account_id,
    )
    if result.endswith(" 0"):
        raise CatalogError("not-found", f"key {key_id} not found")
