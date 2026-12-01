"""Liveness and readiness.

These are separate on purpose. Liveness must not touch the database: a container
that reports unhealthy because Postgres is briefly down gets restarted for no
reason, which makes an outage worse. Readiness is the one a load balancer uses,
and it does check the database.
"""

from __future__ import annotations

import asyncio
from urllib.parse import urlparse

from fastapi import APIRouter, Response, status

from catalog.core.runtime import current_settings
from catalog.core.settings import is_loopback

router = APIRouter()

_DB_PROBE_TIMEOUT = 2.0


@router.get("/healthz", tags=["health"])
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/readyz", tags=["health"])
async def readyz(response: Response) -> dict[str, object]:
    settings = current_settings()
    checks: dict[str, str] = {}
    ready = True

    if not settings.database_url:
        checks["database"] = "not configured"
        ready = False
    else:
        parsed = urlparse(settings.database_url)
        host = parsed.hostname or "localhost"
        port = parsed.port or 5432
        try:
            _, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port), timeout=_DB_PROBE_TIMEOUT
            )
            writer.close()
            await writer.wait_closed()
            checks["database"] = "ok"
        except (TimeoutError, OSError) as exc:
            checks["database"] = f"unreachable: {type(exc).__name__}"
            ready = False

    if not is_loopback(settings.listen) and settings.auth == "disabled":
        checks["auth"] = "disabled on a non-loopback bind"
        ready = False

    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {"ready": ready, "checks": checks}
