"""Database access and migrations."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import asyncpg

MIGRATIONS_DIR = Path(__file__).parent / "migrations"

_ADVISORY_LOCK = 0x63617461  # "cata"

_BOOTSTRAP = """
create table if not exists schema_migrations (
  version    text primary key,
  applied_at timestamptz not null default now()
);
"""


class Database:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    @classmethod
    async def connect(cls, dsn: str, *, min_size: int = 1, max_size: int = 10) -> Database:
        pool = await asyncpg.create_pool(dsn=dsn, min_size=min_size, max_size=max_size)
        return cls(pool)

    async def close(self) -> None:
        await self._pool.close()

    @property
    def pool(self) -> asyncpg.Pool:
        return self._pool

    @asynccontextmanager
    async def acquire(self) -> AsyncIterator[Any]:
        async with self._pool.acquire() as connection:
            yield connection

    async def fetch(self, query: str, *args: object) -> list[asyncpg.Record]:
        return await self._pool.fetch(query, *args)

    async def fetchrow(self, query: str, *args: object) -> asyncpg.Record | None:
        return await self._pool.fetchrow(query, *args)

    async def fetchval(self, query: str, *args: object) -> object:
        return await self._pool.fetchval(query, *args)

    async def execute(self, query: str, *args: object) -> str:
        return await self._pool.execute(query, *args)

    async def ping(self) -> bool:
        try:
            await asyncio.wait_for(self._pool.fetchval("select 1"), timeout=2.0)
        except (TimeoutError, asyncpg.PostgresError, OSError):
            return False
        return True

    async def migrate(self) -> list[str]:
        """Apply pending migrations under an advisory lock.

        Safe to run on every start and safe to run from several processes at
        once: the lock makes exactly one of them do the work.
        """
        applied: list[str] = []
        async with self._pool.acquire() as connection, connection.transaction():
            await connection.execute("select pg_advisory_xact_lock($1)", _ADVISORY_LOCK)
            await connection.execute(_BOOTSTRAP)
            done = {
                row["version"]
                for row in await connection.fetch("select version from schema_migrations")
            }
            for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
                if path.name in done:
                    continue
                await connection.execute(path.read_text(encoding="utf-8"))
                await connection.execute(
                    "insert into schema_migrations (version) values ($1)", path.name
                )
                applied.append(path.name)
        return applied
