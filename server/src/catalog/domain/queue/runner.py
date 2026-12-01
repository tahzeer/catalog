"""Compile runner.

The same asyncio loop runs inside `catalog serve` and `catalog worker`.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import shutil
import tempfile
from pathlib import Path
from typing import Any

import asyncpg

from catalog.adapters.engine.base import (
    CompileInput,
    CompileOutput,
    Engine,
    EngineLimitError,
    Limits,
)
from catalog.adapters.storage.base import artifact_key, data_key
from catalog.adapters.storage.local import LocalStorage
from catalog.core import hashing
from catalog.core.errors import CatalogError
from catalog.core.ids import uuid7
from catalog.core.logging import get_logger
from catalog.core.settings import Settings
from catalog.db import Database

log = get_logger("catalog.runner")

MAX_ATTEMPTS = 3
RECOVERY_AFTER = "2 minutes"
NOTIFY_CHANNEL = "catalog_jobs"


class Runner:
    def __init__(
        self,
        db: Database,
        storage: LocalStorage,
        engine: Engine,
        settings: Settings,
    ) -> None:
        self._db = db
        self._storage = storage
        self._engine = engine
        self._settings = settings

    async def run(self, stop: asyncio.Event) -> None:
        wake = asyncio.Event()
        connection = await self._db.pool.acquire()

        def on_notify(*_: object) -> None:
            wake.set()

        await connection.add_listener(NOTIFY_CHANNEL, on_notify)
        log.info("runner.started", engine=self._engine.id())
        try:
            while not stop.is_set():
                worked = await self.run_once()
                if worked:
                    continue
                await self.recover()
                with contextlib.suppress(asyncio.TimeoutError):
                    await asyncio.wait_for(wake.wait(), timeout=1.0)
                wake.clear()
        finally:
            await connection.remove_listener(NOTIFY_CHANNEL, on_notify)
            await self._db.pool.release(connection)
            log.info("runner.stopped")

    async def run_once(self) -> bool:
        row = await self._claim()
        if row is None:
            return False
        await self._process(row)
        return True

    async def recover(self) -> tuple[int, int]:
        requeued = await self._db.execute(
            f"""
            update renders
               set status = 'queued', heartbeat_at = null
             where status = 'running'
               and heartbeat_at < now() - interval '{RECOVERY_AFTER}'
               and attempts < {MAX_ATTEMPTS}
            """
        )
        failed = await self._db.execute(
            f"""
            update renders
               set status = 'failed',
                   finished_at = now(),
                   error = jsonb_build_object(
                     'type', 'https://catalog.dev/errors/max-attempts-exceeded',
                     'title', 'Render exceeded the retry limit')
             where status = 'running'
               and heartbeat_at < now() - interval '{RECOVERY_AFTER}'
               and attempts >= {MAX_ATTEMPTS}
            """
        )
        return _affected(requeued), _affected(failed)

    async def _claim(self) -> asyncpg.Record | None:
        return await self._db.fetchrow(
            f"""
            with next as (
              select id from renders
               where status = 'queued'
                 and attempts < {MAX_ATTEMPTS}
               order by created_at
               for update skip locked
               limit 1
            )
            update renders r
               set status = 'running',
                   started_at = coalesce(r.started_at, now()),
                   heartbeat_at = now(),
                   attempts = r.attempts + 1
              from next
             where r.id = next.id
            returning r.*
            """
        )

    async def _heartbeat(self, render_id: str, stop: asyncio.Event) -> None:
        interval = max(1.0, min(15.0, self._settings.compile_timeout / 2))
        while not stop.is_set():
            try:
                await asyncio.wait_for(stop.wait(), timeout=interval)
            except TimeoutError:
                await self._db.execute(
                    "update renders set heartbeat_at = now() where id = $1", render_id
                )

    async def _process(self, row: asyncpg.Record) -> None:
        render_id = str(row["id"])
        stop = asyncio.Event()
        heartbeat = asyncio.create_task(self._heartbeat(render_id, stop))
        try:
            version = await self._db.fetchrow(
                """
                select v.*, t.namespace, t.slug
                  from template_versions v
                  join templates t on t.id = v.template_id
                 where v.id = $1
                """,
                row["template_version_id"],
            )
            if version is None:
                raise CatalogError("internal", "template version disappeared")

            files = await self._load_files(version["blob_key"])
            output = await self._compile(version, files, row)

            artifact_id = await self._store(output, render_id)
            await self._db.execute(
                """
                update renders
                   set status = 'succeeded',
                       artifact_id = $2,
                       page_count = $3,
                       duration_ms = $4,
                       finished_at = now()
                 where id = $1
                """,
                row["id"],
                artifact_id,
                output.page_count,
                output.duration_ms,
            )
            await self._db.execute(
                """
                insert into usage_events (id, account_id, kind, ref_id, meta)
                values ($1, $2, 'render', $3, $4)
                """,
                uuid7(),
                row["account_id"],
                row["id"],
                json.dumps({"pages": output.page_count, "bytes": len(output.data)}),
            )
            log.info(
                "render.succeeded",
                render_id=render_id,
                pages=output.page_count,
                bytes=len(output.data),
                duration_ms=output.duration_ms,
            )
        except CatalogError as exc:
            await self._fail(row["id"], exc.problem().model_dump(exclude_none=True))
        except EngineLimitError as exc:
            await self._fail(row["id"], {"type": "limit-exceeded", "detail": str(exc)})
        except Exception as exc:
            from catalog.adapters.engine.base import CompileError

            if isinstance(exc, CompileError):
                await self._fail(
                    row["id"],
                    {
                        "type": "https://catalog.dev/errors/compile-failed",
                        "title": "Template failed to compile",
                        "detail": str(exc),
                        "diagnostics": [item.to_dict() for item in exc.diagnostics],
                    },
                )
            else:
                log.exception("render.crashed", render_id=render_id)
                await self._fail(row["id"], {"type": "internal", "detail": str(exc)})
        finally:
            stop.set()
            heartbeat.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await heartbeat

    async def _load_files(self, blob_key: str) -> dict[str, bytes]:
        root = self._storage.path(blob_key)
        files: dict[str, bytes] = {}
        for path in sorted(root.rglob("*")):
            if path.is_file():
                files[path.relative_to(root).as_posix()] = path.read_bytes()
        if not files:
            raise CatalogError("internal", "template blob is empty")
        return files

    async def _compile(
        self, version: asyncpg.Record, files: dict[str, bytes], row: asyncpg.Record
    ) -> CompileOutput:
        digest = bytes(row["data_hash"]).hex()
        try:
            payload = await self._storage.get(data_key(digest))
        except FileNotFoundError as exc:
            raise CatalogError("internal", "render payload is missing from storage") from exc

        workdir = Path(tempfile.mkdtemp(prefix="catalog-render-"))
        try:
            for relative, data in files.items():
                target = workdir / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)

            return await self._engine.compile(
                CompileInput(
                    root=workdir,
                    entry=version["entry_file"],
                    data_json=payload,
                    format=row["format"],
                    epoch=0,
                    limits=Limits(
                        max_pages=self._settings.max_pages,
                        max_bytes=self._settings.max_artifact_bytes,
                        wall_clock=float(self._settings.compile_timeout),
                    ),
                )
            )
        finally:
            shutil.rmtree(workdir, ignore_errors=True)

    async def _store(self, output: CompileOutput, render_id: str) -> str:
        digest = hashing.sha256_hex(output.data)
        key = artifact_key(digest)
        await self._storage.put(key, output.data)

        artifact_id = await self._db.fetchval(
            """
            insert into artifacts (id, sha256, storage_key, content_type, size_bytes, page_count)
            values ($1, $2, $3, $4, $5, $6)
            on conflict (sha256) do update set sha256 = artifacts.sha256
            returning id
            """,
            uuid7(),
            bytes.fromhex(digest),
            key,
            output.content_type,
            len(output.data),
            output.page_count,
        )

        content_hash = await self._db.fetchval(
            "select content_hash from renders where id = $1", render_id
        )
        await self._db.execute(
            """
            insert into render_cache (content_hash, artifact_id)
            values ($1, $2)
            on conflict (content_hash) do nothing
            """,
            content_hash,
            artifact_id,
        )
        return str(artifact_id)

    async def _fail(self, render_id: object, error: dict[str, Any]) -> None:
        await self._db.execute(
            """
            update renders
               set status = 'failed', error = $2, finished_at = now()
             where id = $1
            """,
            render_id,
            json.dumps(error),
        )


def _affected(command_tag: str) -> int:
    try:
        return int(command_tag.rsplit(" ", 1)[-1])
    except (ValueError, IndexError):
        return 0
