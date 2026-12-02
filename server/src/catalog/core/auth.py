"""Identity.

Two kinds of caller: a person with a session cookie, and a machine with an API
key. Both resolve to a Principal, so route code never cares which.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import secrets
from dataclasses import dataclass
from typing import cast

import asyncpg
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from catalog.core.errors import CatalogError
from catalog.db import Database

KEY_PREFIX = "cat_"
PREFIX_LENGTH = 12
OSS_ACCOUNT = "00000000-0000-7000-8000-000000000001"
ALL_SCOPES = frozenset({"templates:read", "templates:write", "render", "keys:write"})
DEFAULT_SCOPES = frozenset({"templates:read", "render"})

SESSION_COOKIE = "catalog_session"
SESSION_DAYS = 30

_hasher = PasswordHasher()


@dataclass(frozen=True)
class Principal:
    account_id: str
    key_id: str | None
    scopes: frozenset[str]
    user_id: str | None = None

    def require(self, scope: str) -> None:
        if scope not in self.scopes:
            raise CatalogError("forbidden", f"key lacks the {scope} scope")


# Passwords -------------------------------------------------------------


def hash_password(password: str) -> str:
    if len(password) < 10:
        raise CatalogError("bad-request", "password must be at least 10 characters")
    return _hasher.hash(password)


def verify_password(password: str, stored: str) -> bool:
    try:
        return _hasher.verify(stored, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


# Sessions --------------------------------------------------------------


def _token_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


async def create_session(
    db: Database,
    *,
    user_id: str,
    user_agent: str | None = None,
    ip: str | None = None,
) -> str:
    from catalog.core.ids import uuid7

    token = secrets.token_urlsafe(32)
    expires = dt.datetime.now(dt.UTC) + dt.timedelta(days=SESSION_DAYS)
    await db.execute(
        """
        insert into sessions (id, user_id, token_hash, user_agent, ip, expires_at)
        values ($1, $2, $3, $4, $5::inet, $6)
        """,
        uuid7(),
        user_id,
        _token_hash(token),
        user_agent,
        ip,
        expires,
    )
    return token


async def resolve_session(db: Database, token: str) -> asyncpg.Record | None:
    row = await db.fetchrow(
        """
        select s.id as session_id, s.user_id, s.expires_at,
               u.email, u.name
          from sessions s
          join users u on u.id = s.user_id
         where s.token_hash = $1
        """,
        _token_hash(token),
    )
    if row is None:
        return None
    if row["expires_at"] < dt.datetime.now(dt.UTC):
        await db.execute("delete from sessions where id = $1", row["session_id"])
        return None
    await db.execute("update sessions set last_used_at = now() where id = $1", row["session_id"])
    return row


async def delete_session(db: Database, token: str) -> None:
    await db.execute("delete from sessions where token_hash = $1", _token_hash(token))


async def count_users(db: Database) -> int:
    value = await db.fetchval("select count(*) from users")
    return int(cast(int, value)) if value is not None else 0


# API keys --------------------------------------------------------------


def generate_key() -> tuple[str, str]:
    token = KEY_PREFIX + secrets.token_urlsafe(32)
    return token, token[:PREFIX_LENGTH]


def hash_key(token: str, pepper: str) -> bytes:
    return hashlib.sha256((pepper + token).encode()).digest()


async def create_key(
    db: Database,
    *,
    account_id: str,
    name: str,
    pepper: str,
    scopes: frozenset[str] | None = None,
) -> tuple[str, asyncpg.Record]:
    from catalog.core.ids import uuid7

    token, prefix = generate_key()
    row = await db.fetchrow(
        """
        insert into api_keys (id, account_id, name, prefix, key_hash, scopes)
        values ($1, $2, $3, $4, $5, $6)
        returning id, name, prefix, scopes, created_at, last_used_at, revoked_at
        """,
        uuid7(),
        account_id,
        name,
        prefix,
        hash_key(token, pepper),
        list(scopes or DEFAULT_SCOPES),
    )
    assert row is not None
    return token, row


async def resolve_key(db: Database, token: str, pepper: str) -> Principal | None:
    row = await db.fetchrow(
        """
        select id, account_id, scopes, expires_at, revoked_at
          from api_keys
         where key_hash = $1
        """,
        hash_key(token, pepper),
    )
    if row is None or row["revoked_at"] is not None:
        return None
    if row["expires_at"] is not None and row["expires_at"] < dt.datetime.now(dt.UTC):
        return None

    await db.execute("update api_keys set last_used_at = now() where id = $1", row["id"])
    return Principal(
        account_id=str(row["account_id"]),
        key_id=str(row["id"]),
        scopes=frozenset(row["scopes"]),
    )
