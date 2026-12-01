"""API keys.

A key is a random token, shown once and stored as a hash. The prefix is kept in
clear so a user can identify a key in a list without seeing the secret.
"""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass

import asyncpg

from catalog.core.errors import CatalogError
from catalog.db import Database

KEY_PREFIX = "cat_"
PREFIX_LENGTH = 12
OSS_ACCOUNT = "00000000-0000-7000-8000-000000000001"
ALL_SCOPES = frozenset({"templates:read", "templates:write", "render", "keys:write"})
DEFAULT_SCOPES = frozenset({"templates:read", "render"})


@dataclass(frozen=True)
class Principal:
    account_id: str
    key_id: str | None
    scopes: frozenset[str]

    def require(self, scope: str) -> None:
        if scope not in self.scopes:
            raise CatalogError("forbidden", f"key lacks the {scope} scope")


def generate() -> tuple[str, str]:
    """Return (full key, visible prefix)."""
    token = KEY_PREFIX + secrets.token_urlsafe(32)
    return token, token[:PREFIX_LENGTH]


def hash_key(token: str, pepper: str) -> bytes:
    return hashlib.sha256((pepper + token).encode("utf-8")).digest()


async def create_key(
    db: Database,
    *,
    account_id: str,
    name: str,
    pepper: str,
    scopes: frozenset[str] | None = None,
) -> tuple[str, asyncpg.Record]:
    from catalog.core.ids import uuid7

    token, prefix = generate()
    row = await db.fetchrow(
        """
        insert into api_keys (id, account_id, name, prefix, key_hash, scopes)
        values ($1, $2, $3, $4, $5, $6)
        returning id, name, prefix, scopes, created_at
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


async def resolve(db: Database, token: str, pepper: str) -> Principal | None:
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
    if row["expires_at"] is not None:
        import datetime as dt

        if row["expires_at"] < dt.datetime.now(dt.UTC):
            return None

    await db.execute("update api_keys set last_used_at = now() where id = $1", row["id"])
    return Principal(
        account_id=str(row["account_id"]),
        key_id=str(row["id"]),
        scopes=frozenset(row["scopes"]),
    )
