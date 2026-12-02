"""Request dependencies."""

from __future__ import annotations

import re
from typing import Annotated

from fastapi import Depends, Request

from catalog.adapters.storage.base import Storage
from catalog.core.auth import (
    ALL_SCOPES,
    OSS_ACCOUNT,
    SESSION_COOKIE,
    Principal,
    resolve_key,
    resolve_session,
)
from catalog.core.errors import CatalogError
from catalog.core.settings import Settings
from catalog.db import Database

_WAIT = re.compile(r"wait=(\d+)")


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> Database:
    database = getattr(request.app.state, "db", None)
    if database is None:
        raise CatalogError("unavailable", "database is not reachable")
    return database


def get_storage(request: Request) -> Storage:
    storage = getattr(request.app.state, "storage", None)
    if storage is None:
        raise CatalogError("unavailable", "storage is not configured")
    return storage


def pepper(settings: Settings) -> str:
    return settings.key_pepper or settings.signing_secret or "dev-pepper"


async def get_principal(
    request: Request,
    db: Annotated[Database, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Principal:
    if settings.auth == "disabled":
        return Principal(account_id=OSS_ACCOUNT, key_id=None, scopes=ALL_SCOPES)

    session = request.cookies.get(SESSION_COOKIE)
    if session:
        row = await resolve_session(db, session)
        if row is not None:
            return Principal(
                account_id=OSS_ACCOUNT,
                key_id=None,
                scopes=ALL_SCOPES,
                user_id=str(row["user_id"]),
            )

    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise CatalogError("unauthorized", "sign in or send a key")

    principal = await resolve_key(db, token, pepper(settings))
    if principal is None:
        raise CatalogError("unauthorized", "invalid or revoked key")
    return principal


def wait_budget(request: Request, settings: Settings) -> float:
    prefer = request.headers.get("prefer", "").lower()
    if "respond-async" in prefer:
        return 0.0
    match = _WAIT.search(prefer)
    if match:
        return min(float(match.group(1)), float(settings.max_wait))
    return float(settings.default_wait)


def base_url(request: Request, settings: Settings) -> str:
    if settings.base_url:
        return settings.base_url
    return str(request.base_url).rstrip("/")


SettingsDep = Annotated[Settings, Depends(get_settings)]
DatabaseDep = Annotated[Database, Depends(get_db)]
StorageDep = Annotated[Storage, Depends(get_storage)]
PrincipalDep = Annotated[Principal, Depends(get_principal)]
