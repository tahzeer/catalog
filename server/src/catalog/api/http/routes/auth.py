"""Sign up once, then sign in."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from catalog.api.http.deps import DatabaseDep, SettingsDep
from catalog.core import auth
from catalog.core.errors import CatalogError

router = APIRouter(prefix="/v1/auth", tags=["auth"])


class SetupBody(BaseModel):
    email: str
    password: str
    name: str | None = None


class LoginBody(BaseModel):
    email: str
    password: str


def _cookie(response: Response, token: str, secure: bool) -> None:
    response.set_cookie(
        auth.SESSION_COOKIE,
        token,
        max_age=auth.SESSION_DAYS * 86_400,
        httponly=True,
        samesite="lax",
        secure=secure,
        path="/",
    )


def _public(row: Any) -> dict[str, Any]:
    return {"id": str(row["id"]), "email": row["email"], "name": row["name"]}


@router.get("/state")
async def state(request: Request, db: DatabaseDep) -> dict[str, Any]:
    users = await auth.count_users(db)
    token = request.cookies.get(auth.SESSION_COOKIE)
    row = await auth.resolve_session(db, token) if token else None
    user = None
    if row is not None:
        found = await db.fetchrow("select id, email, name from users where id = $1", row["user_id"])
        user = _public(found) if found else None
    return {"setup_required": users == 0, "user": user}


@router.post("/setup", status_code=201)
async def setup(
    body: SetupBody, request: Request, response: Response, db: DatabaseDep, settings: SettingsDep
) -> dict[str, Any]:
    if await auth.count_users(db) > 0:
        raise CatalogError("conflict", "this instance already has an account")

    email = body.email.strip().lower()
    if "@" not in email or len(email) > 320:
        raise CatalogError("bad-request", "a valid email is required")

    from catalog.core.ids import uuid7

    user_id = uuid7()
    await db.execute(
        "insert into users (id, email, name, password_hash) values ($1, $2, $3, $4)",
        user_id,
        email,
        body.name,
        auth.hash_password(body.password),
    )
    token = await auth.create_session(
        db,
        user_id=str(user_id),
        user_agent=request.headers.get("user-agent"),
        ip=request.client.host if request.client else None,
    )
    _cookie(response, token, bool(settings.base_url and settings.base_url.startswith("https")))
    return {"id": str(user_id), "email": email, "name": body.name}


@router.post("/login")
async def login(
    body: LoginBody, request: Request, response: Response, db: DatabaseDep, settings: SettingsDep
) -> dict[str, Any]:
    row = await db.fetchrow(
        "select id, email, name, password_hash from users where lower(email) = lower($1)",
        body.email.strip(),
    )
    if row is None or not auth.verify_password(body.password, row["password_hash"]):
        raise CatalogError("unauthorized", "email or password is wrong")

    await db.execute("update users set last_login_at = now() where id = $1", row["id"])
    token = await auth.create_session(
        db,
        user_id=str(row["id"]),
        user_agent=request.headers.get("user-agent"),
        ip=request.client.host if request.client else None,
    )
    _cookie(response, token, bool(settings.base_url and settings.base_url.startswith("https")))
    return _public(row)


@router.post("/logout", status_code=204)
async def logout(request: Request, response: Response, db: DatabaseDep) -> None:
    token = request.cookies.get(auth.SESSION_COOKIE)
    if token:
        await auth.delete_session(db, token)
    response.delete_cookie(auth.SESSION_COOKIE, path="/")


@router.get("/me")
async def me(request: Request, db: DatabaseDep) -> dict[str, Any]:
    token = request.cookies.get(auth.SESSION_COOKIE)
    row = await auth.resolve_session(db, token) if token else None
    if row is None:
        raise CatalogError("unauthorized", "not signed in")
    found = await db.fetchrow("select id, email, name from users where id = $1", row["user_id"])
    if found is None:
        raise CatalogError("unauthorized", "not signed in")
    return _public(found)
