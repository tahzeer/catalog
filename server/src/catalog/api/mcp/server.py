"""MCP server, built on fastmcp.

Seven tools over Streamable HTTP. The protocol, sessions and SSE are the
library's job; these functions are only the domain calls.
"""

from __future__ import annotations

import json
from contextvars import ContextVar
from typing import Any

from fastmcp import FastMCP
from starlette.types import ASGIApp, Receive, Scope, Send

from catalog import __version__
from catalog.core.auth import Principal, resolve_key
from catalog.core.errors import CatalogError
from catalog.domain.registry import repository
from catalog.domain.renders import service
from catalog.runtime import current_db, current_settings, current_storage

_principal: ContextVar[Principal | None] = ContextVar("catalog_principal", default=None)


def current_principal() -> Principal:
    """The principal the bearer middleware resolved for this request."""
    principal = _principal.get()
    if principal is None:
        raise CatalogError("unauthorized", "no principal on this request")
    return principal


async def _version(template: str, version: str | None) -> repository.VersionRecord:
    namespace, slug = service.split_template(template)
    exact, channel = service.version_ref(version)
    return await repository.resolve(
        db=current_db(), namespace=namespace, slug=slug, version=exact, channel=channel
    )


class Services:
    @staticmethod
    def settings():
        return current_settings()

    @staticmethod
    def db():
        return current_db()

    @staticmethod
    def storage():
        return current_storage()


class BearerAuth:
    """Reject requests without a valid key before the protocol sees them."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = {key.decode(): value.decode() for key, value in scope.get("headers", [])}
        scheme, _, token = headers.get("authorization", "").partition(" ")
        principal = None
        if scheme.lower() == "bearer" and token:
            settings = current_settings()
            pepper = settings.key_pepper or settings.signing_secret or "dev-pepper"
            try:
                principal = await resolve_key(current_db(), token, pepper)
            except Exception:
                principal = None

        if principal is None:
            body = json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32001, "message": "unauthorized"},
                }
            ).encode()
            await send(
                {
                    "type": "http.response.start",
                    "status": 401,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"www-authenticate", b"Bearer"),
                        (b"content-length", str(len(body)).encode()),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return

        scope.setdefault("state", {})
        scope["state"]["principal"] = principal
        reset = _principal.set(principal)
        try:
            await self.app(scope, receive, send)
        finally:
            _principal.reset(reset)


def build() -> FastMCP:
    mcp = FastMCP(
        name="catalog",
        version=__version__,
        instructions=(
            "Render documents from versioned templates. Work in order: "
            "list_templates, then get_template_schema, then validate_document_data, "
            "then render_document."
        ),
    )

    @mcp.tool
    async def list_templates(query: str | None = None, limit: int = 20) -> dict[str, Any]:
        """List templates with their latest and stable versions."""
        current_principal().require("templates:read")
        items = await repository.list_templates(Services.db(), query=query, limit=min(limit, 50))
        return {"templates": items}

    @mcp.tool
    async def get_template_schema(template: str, version: str = "stable") -> dict[str, Any]:
        """Return the JSON Schema a template version expects. Call before rendering."""
        current_principal().require("templates:read")
        record = await _version(template, version)
        return {
            "template": f"{record.namespace}/{record.slug}",
            "version": record.version,
            "schema": record.schema,
            "sample": record.sample_data,
        }

    @mcp.tool
    async def validate_document_data(
        template: str, data: dict[str, Any], version: str = "stable"
    ) -> dict[str, Any]:
        """Validate data against a template schema without rendering."""
        current_principal().require("templates:read")
        record = await _version(template, version)
        errors = repository.validation_errors(record.schema, data)
        return {
            "valid": not errors,
            "errors": [error.model_dump() for error in errors],
        }

    @mcp.tool
    async def render_document(
        template: str,
        data: dict[str, Any],
        version: str = "stable",
        format: str = "pdf",
    ) -> dict[str, Any]:
        """Render one document. If status is queued, poll with get_render."""
        principal = current_principal()
        principal.require("render")
        record = await _version(template, version)
        prepared = await service.prepare(
            Services.db(),
            Services.storage(),
            Services.settings(),
            account_id=str(principal.account_id),
            api_key_id=principal.key_id,
            request=service.RenderRequest(
                template=f"{record.namespace}/{record.slug}",
                version=record.version,
                format=format,
                data=data,
            ),
        )
        if prepared.cache_hit:
            row = await service.fetch(Services.db(), prepared.id)
        else:
            row = await service.wait_for(
                Services.db(), prepared.id, float(Services.settings().default_wait)
            )
        if row is None:
            return {"id": prepared.id, "status": "queued", "poll": f"/v1/renders/{prepared.id}"}
        return service.to_public(row, settings=Services.settings(), base_url=_base_url())

    @mcp.tool
    async def render_documents(
        template: str,
        items: list[dict[str, Any]],
        version: str = "stable",
        format: str = "pdf",
    ) -> dict[str, Any]:
        """Render many documents from one template. Poll with get_batch."""
        principal = current_principal()
        principal.require("render")
        record = await _version(template, version)
        batch_id, _ = await service.prepare_batch(
            Services.db(),
            Services.storage(),
            Services.settings(),
            account_id=str(principal.account_id),
            api_key_id=principal.key_id,
            request=service.RenderRequest(
                template=f"{record.namespace}/{record.slug}",
                version=record.version,
                format=format,
            ),
            items=[{"data": item.get("data", {})} for item in items],
        )
        return await service.to_public_batch(
            Services.db(), batch_id, settings=Services.settings(), base_url=_base_url()
        )

    @mcp.tool
    async def get_render(id: str) -> dict[str, Any]:
        """Check a render by id."""
        current_principal().require("render")
        row = await service.fetch(Services.db(), id)
        if row is None:
            raise CatalogError("not-found", f"render {id} not found")
        return service.to_public(row, settings=Services.settings(), base_url=_base_url())

    @mcp.tool
    async def get_batch(id: str) -> dict[str, Any]:
        """Check a batch by id, including per-item status and the archive URL."""
        current_principal().require("render")
        return await service.to_public_batch(
            Services.db(), id, settings=Services.settings(), base_url=_base_url()
        )

    return mcp


def _base_url() -> str:
    return current_settings().base_url or f"http://localhost:{current_settings().port}"


def build_http() -> tuple[ASGIApp, Any]:
    """Return the auth-wrapped ASGI app and the lifespan the parent must run."""
    inner = build().http_app(path="/", stateless_http=True, json_response=True, transport="http")
    return BearerAuth(inner), inner.lifespan
