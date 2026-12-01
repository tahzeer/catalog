"""Signed artifact downloads."""

from __future__ import annotations

import time

from fastapi import APIRouter
from fastapi.responses import FileResponse

from catalog.api.http.deps import DatabaseDep, SettingsDep, StorageDep
from catalog.core import hashing
from catalog.core.errors import CatalogError

router = APIRouter(prefix="/v1", tags=["artifacts"])


@router.get("/artifacts/{sha256}")
async def download(
    sha256: str,
    exp: int,
    sig: str,
    db: DatabaseDep,
    storage: StorageDep,
    settings: SettingsDep,
) -> FileResponse:
    secret = (settings.signing_secret or "dev-signing-secret").encode()
    if not hashing.verify_artifact(secret, sha256, exp, sig, now=int(time.time())):
        raise CatalogError("forbidden", "invalid or expired signature")

    row = await db.fetchrow(
        "select storage_key, content_type from artifacts where sha256 = $1",
        bytes.fromhex(sha256),
    )
    if row is None:
        raise CatalogError("not-found", "artifact not found")

    path = storage.path(row["storage_key"])
    if not path.is_file():
        raise CatalogError("gone", "artifact has been reaped")

    return FileResponse(
        path,
        media_type=row["content_type"],
        filename=f"{sha256}{path.suffix or '.bin'}",
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )
