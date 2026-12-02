"""FastAPI application factory."""

from __future__ import annotations

import asyncio
import contextlib
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

import asyncpg
import structlog
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from catalog import __version__
from catalog.adapters.storage import build_storage
from catalog.adapters.storage.base import Storage
from catalog.api.http.routes import (
    artifacts,
    auth,
    health,
    keys,
    meta,
    preview,
    renders,
    templates,
    validate,
)
from catalog.api.mcp.server import build_http
from catalog.core.errors import install_handlers
from catalog.core.ids import new_id
from catalog.core.logging import configure
from catalog.core.runtime import reset as reset_runtime
from catalog.core.runtime import set_backend, set_settings
from catalog.core.settings import Settings, load_settings
from catalog.db import Database

log = structlog.get_logger("catalog.api")
WEB_DIR = Path(os.environ.get("CATALOG_WEB_DIR", "/app/web"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings: Settings = app.state.settings
    app.state.db = None
    app.state.storage = None
    task: asyncio.Task[None] | None = None

    if settings.database_url:
        try:
            database = await Database.connect(settings.database_url)
            await database.migrate()
            storage = build_storage(settings)
            app.state.db = database
            app.state.storage = storage
            set_backend(database, storage)
            if os.environ.get("CATALOG_RUNNER", "1") != "0":
                task = _start_runner(app, database, app.state.storage, settings)
        except (OSError, asyncpg.PostgresError) as exc:
            log.warning("database.unavailable", error=str(exc))

    try:
        async with app.state.mcp_lifespan(app):
            yield
    finally:
        reset_runtime()
        if task is not None:
            app.state.stop.set()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        if app.state.db is not None:
            await app.state.db.close()


def _start_runner(app: FastAPI, db: Database, storage: Storage, settings: Settings):
    from catalog.adapters.engine.typst import TypstEngine
    from catalog.domain.queue.runner import Runner

    engine = TypstEngine(version=settings.engine)
    runner = Runner(db, storage, engine, settings)
    stop = asyncio.Event()
    app.state.stop = stop
    return asyncio.create_task(runner.run(stop))


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = set_settings(settings or load_settings())
    configure(fmt=resolved.log_format)

    app = FastAPI(
        title="Catalog",
        version=__version__,
        summary="Deterministic document rendering with a published input contract",
        lifespan=lifespan,
    )
    app.state.settings = resolved
    install_handlers(app)
    _install_request_logging(app)

    for module in (
        health,
        meta,
        auth,
        keys,
        templates,
        validate,
        preview,
        renders,
        artifacts,
    ):
        app.include_router(module.router)

    mcp_app, mcp_lifespan = build_http()
    app.mount("/mcp", mcp_app)
    app.state.mcp_lifespan = mcp_lifespan
    _install_static(app)

    if problems := resolved.validate_settings():
        log.warning("settings.incomplete", problems=problems)

    return app


def _install_request_logging(app: FastAPI) -> None:
    @app.middleware("http")
    async def mcp_trailing_slash(request: Request, call_next):  # type: ignore[no-untyped-def]
        # fastmcp mounts at /mcp but its inner route is "/", which makes a bare
        # POST /mcp redirect to /mcp/. Clients do not follow that for POST.
        if request.scope.get("path") == "/mcp":
            request.scope["path"] = "/mcp/"
            request.scope["raw_path"] = b"/mcp/"
        return await call_next(request)

    @app.middleware("http")
    async def request_context(request: Request, call_next):  # type: ignore[no-untyped-def]
        request_id = request.headers.get("x-request-id") or new_id("req")
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        started = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Request-Id"] = request_id
        log.info(
            "request.completed",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=round((time.perf_counter() - started) * 1000, 2),
        )
        return response


def _install_static(app: FastAPI) -> None:
    index = WEB_DIR / "index.html"
    if not index.is_file():
        return

    if (WEB_DIR / "_app").is_dir():
        app.mount("/_app", StaticFiles(directory=WEB_DIR / "_app"), name="app")

    @app.get("/{path:path}", include_in_schema=False)
    async def spa(path: str):  # type: ignore[no-untyped-def]
        if path.startswith(("v1/", "_app/")) or path in {
            "healthz",
            "readyz",
            "docs",
            "openapi.json",
        }:
            from fastapi import HTTPException

            raise HTTPException(status_code=404, detail="Not Found")
        candidate = WEB_DIR / path
        if path and candidate.is_file() and WEB_DIR in candidate.resolve().parents:
            return FileResponse(candidate)
        return FileResponse(index)
