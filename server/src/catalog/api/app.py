"""FastAPI application factory."""

from __future__ import annotations

import os
import time
from pathlib import Path

import structlog
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from catalog import __version__
from catalog.api.routes import health, meta
from catalog.api.runtime import set_settings
from catalog.errors import install_handlers
from catalog.ids import new_id
from catalog.logging import configure
from catalog.settings import Settings, load_settings

_WEB_DIR_ENV = "CATALOG_WEB_DIR"
_DEFAULT_WEB_DIR = Path("/app/web")


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = set_settings(settings or load_settings())

    configure(fmt=resolved.log_format)
    log = structlog.get_logger("catalog.api")

    app = FastAPI(
        title="Catalog",
        version=__version__,
        summary="Deterministic document rendering with a published input contract",
        docs_url="/docs",
        openapi_url="/openapi.json",
    )

    install_handlers(app)

    @app.middleware("http")
    async def request_context(request: Request, call_next):  # type: ignore[no-untyped-def]
        request_id = request.headers.get("x-request-id") or new_id("req")
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            log.exception(
                "request.failed",
                method=request.method,
                path=request.url.path,
                request_id=request_id,
            )
            raise
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        response.headers["X-Request-Id"] = request_id
        log.info(
            "request.completed",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=duration_ms,
            request_id=request_id,
        )
        return response

    # Route order matters. Health and meta are literal paths and are registered
    # before any parameterised route that could shadow them.
    app.include_router(health.router)
    app.include_router(meta.router)

    _install_static(app)

    if problems := resolved.validate_settings():
        log.warning("settings.incomplete", problems=problems)

    return app


def _install_static(app: FastAPI) -> None:
    """Serve the built SvelteKit app when it is present.

    Absent in development, where Vite serves it. Present in the image.
    """
    web_dir = Path(os.environ.get(_WEB_DIR_ENV) or _DEFAULT_WEB_DIR)
    index = web_dir / "index.html"
    if not index.is_file():
        return

    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles

    app.mount("/assets", StaticFiles(directory=web_dir / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    async def spa(path: str):  # type: ignore[no-untyped-def]
        # Never swallow the API. An unknown /v1 path must stay a 404, not an
        # HTML page with status 200.
        if path.startswith(("v1/", "assets/")) or path in {
            "healthz",
            "readyz",
            "docs",
            "openapi.json",
        }:
            from fastapi import HTTPException

            raise HTTPException(status_code=404, detail="Not Found")

        candidate = web_dir / path
        if path and candidate.is_file() and web_dir in candidate.resolve().parents:
            return FileResponse(candidate)
        # adapter-static emits a single index.html; every unknown path is a client route.
        return FileResponse(index)


__all__ = ["JSONResponse", "create_app"]
