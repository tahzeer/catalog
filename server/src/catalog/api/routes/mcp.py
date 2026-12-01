"""MCP over Streamable HTTP.

A minimal, correct JSON-RPC surface: initialize, tools/list, tools/call. Single
responses rather than SSE, which the transport allows.
"""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from catalog import __version__
from catalog.api.deps import (
    DatabaseDep,
    PrincipalDep,
    SettingsDep,
    StorageDep,
    base_url,
)
from catalog.errors import CatalogError
from catalog.registry import repository
from catalog.renders import service

router = APIRouter(tags=["mcp"])

PROTOCOL_VERSION = "2025-06-18"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "list_templates",
        "description": (
            "List document templates. Call this first, then get_template_schema, "
            "then validate_document_data, then render_document."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 20},
            },
        },
        "outputSchema": {
            "type": "object",
            "properties": {"templates": {"type": "array", "items": {"type": "object"}}},
        },
    },
    {
        "name": "get_template_schema",
        "description": "Return the JSON Schema for a template version. Always call before rendering.",
        "inputSchema": {
            "type": "object",
            "required": ["template"],
            "properties": {
                "template": {"type": "string", "examples": ["local/invoice"]},
                "version": {"type": "string", "default": "stable"},
            },
        },
        "outputSchema": {
            "type": "object",
            "properties": {
                "template": {"type": "string"},
                "version": {"type": "string"},
                "schema": {"type": "object"},
            },
        },
    },
    {
        "name": "validate_document_data",
        "description": "Validate data against a template schema without rendering. Free and fast.",
        "inputSchema": {
            "type": "object",
            "required": ["template", "data"],
            "properties": {
                "template": {"type": "string"},
                "version": {"type": "string", "default": "stable"},
                "data": {"type": "object"},
            },
        },
    },
    {
        "name": "render_document",
        "description": "Render one document. If status is queued, poll with get_render.",
        "inputSchema": {
            "type": "object",
            "required": ["template", "data"],
            "properties": {
                "template": {"type": "string"},
                "version": {"type": "string", "default": "stable"},
                "format": {"type": "string", "enum": ["pdf", "svg", "png"], "default": "pdf"},
                "data": {"type": "object"},
            },
        },
    },
    {
        "name": "render_documents",
        "description": "Render many documents from one template. Poll with get_batch.",
        "inputSchema": {
            "type": "object",
            "required": ["template", "items"],
            "properties": {
                "template": {"type": "string"},
                "version": {"type": "string", "default": "stable"},
                "format": {"type": "string", "enum": ["pdf", "svg", "png"], "default": "pdf"},
                "items": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": 100,
                    "items": {
                        "type": "object",
                        "properties": {"data": {"type": "object"}},
                    },
                },
            },
        },
    },
    {
        "name": "get_render",
        "description": "Check a queued document by id.",
        "inputSchema": {
            "type": "object",
            "required": ["id"],
            "properties": {"id": {"type": "string"}},
        },
    },
    {
        "name": "get_batch",
        "description": "Check a batch by id. Returns per-item status and an archive URL.",
        "inputSchema": {
            "type": "object",
            "required": ["id"],
            "properties": {"id": {"type": "string"}},
        },
    },
]


class JsonRpc(BaseModel):
    jsonrpc: str = "2.0"
    id: int | str | None = None
    method: str
    params: dict[str, Any] = Field(default_factory=dict)


def _ok(request_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _error(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def _text(payload: dict[str, Any], *, is_error: bool = False) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": json.dumps(payload)}],
        "structuredContent": payload,
        "isError": is_error,
    }


@router.post("/mcp")
async def mcp(
    request: Request,
    principal: PrincipalDep,
    db: DatabaseDep,
    storage: StorageDep,
    settings: SettingsDep,
):  # type: ignore[no-untyped-def]
    try:
        body = await request.json()
    except ValueError:
        return JSONResponse(_error(None, -32700, "parse error"), status_code=400)

    if not isinstance(body, dict):
        return JSONResponse(_error(None, -32600, "invalid request"), status_code=400)

    call = JsonRpc.model_validate(body)
    if call.id is None and call.method.startswith("notifications/"):
        return Response(status_code=202)

    response = await _dispatch(call, principal, db, storage, settings, base_url(request, settings))
    return JSONResponse(response, headers={"MCP-Protocol-Version": PROTOCOL_VERSION})


async def _dispatch(
    call: JsonRpc,
    principal: Any,
    db: Any,
    storage: Any,
    settings: Any,
    base: str,
) -> dict[str, Any]:
    if call.method == "initialize":
        return _ok(
            call.id,
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "catalog", "version": __version__},
            },
        )

    if call.method == "ping":
        return _ok(call.id, {})

    if call.method == "tools/list":
        return _ok(call.id, {"tools": TOOLS})

    if call.method != "tools/call":
        return _error(call.id, -32601, f"unknown method: {call.method}")

    name = call.params.get("name")
    arguments = call.params.get("arguments") or {}
    try:
        result = await _call_tool(name, arguments, principal, db, storage, settings, base)
    except CatalogError as exc:
        problem = exc.problem().model_dump(exclude_none=True)
        return _ok(call.id, _text(problem, is_error=True))
    except Exception as exc:
        return _ok(call.id, _text({"detail": str(exc)}, is_error=True))

    return _ok(call.id, _text(result))


async def _call_tool(
    name: Any,
    args: dict[str, Any],
    principal: Any,
    db: Any,
    storage: Any,
    settings: Any,
    base: str,
) -> dict[str, Any]:
    if name == "list_templates":
        templates = await repository.list_templates(
            db, query=args.get("query"), limit=int(args.get("limit", 20))
        )
        return {"templates": templates}

    if name == "get_template_schema":
        namespace, slug = service.split_template(str(args["template"]))
        version = await repository.resolve(
            db,
            namespace=namespace,
            slug=slug,
            version=args.get("version") if _is_exact(args.get("version")) else None,
            channel=None if _is_exact(args.get("version")) else str(args.get("version", "stable")),
        )
        return {
            "template": f"{version.namespace}/{version.slug}",
            "version": version.version,
            "schema": version.schema,
            "sample": version.sample_data,
        }

    if name == "validate_document_data":
        namespace, slug = service.split_template(str(args["template"]))
        version = await repository.resolve(
            db,
            namespace=namespace,
            slug=slug,
            version=args.get("version") if _is_exact(args.get("version")) else None,
            channel=None if _is_exact(args.get("version")) else str(args.get("version", "stable")),
        )
        errors = repository.validation_errors(version.schema, args.get("data", {}))
        return {"valid": not errors, "errors": [error.model_dump() for error in errors]}

    if name == "render_document":
        prepared = await service.prepare(
            db,
            storage,
            settings,
            account_id=principal.account_id,
            api_key_id=principal.key_id,
            request=service.RenderRequest(
                template=str(args["template"]),
                version=args.get("version") if _is_exact(args.get("version")) else None,
                channel=None
                if _is_exact(args.get("version"))
                else str(args.get("version", "stable")),
                format=str(args.get("format", "pdf")),
                data=args.get("data", {}),
            ),
        )
        if prepared.cache_hit:
            row = await service.fetch(db, prepared.id)
        else:
            row = await service.wait_for(db, prepared.id, float(settings.default_wait))
        if row is None:
            return {"id": prepared.id, "status": "queued"}
        return service.to_public(row, settings=settings, base_url=base)

    if name == "render_documents":
        batch_id, _ = await service.prepare_batch(
            db,
            storage,
            settings,
            account_id=principal.account_id,
            api_key_id=principal.key_id,
            request=service.RenderRequest(
                template=str(args["template"]),
                version=args.get("version") if _is_exact(args.get("version")) else None,
                channel=None
                if _is_exact(args.get("version"))
                else str(args.get("version", "stable")),
                format=str(args.get("format", "pdf")),
            ),
            items=[{"data": item.get("data", {})} for item in args.get("items", [])],
        )
        return await service.to_public_batch(db, batch_id, settings=settings, base_url=base)

    if name == "get_render":
        row = await service.fetch(db, str(args["id"]))
        if row is None:
            raise CatalogError("not-found", f"render {args['id']} not found")
        return service.to_public(row, settings=settings, base_url=base)

    if name == "get_batch":
        return await service.to_public_batch(db, str(args["id"]), settings=settings, base_url=base)

    raise CatalogError("bad-request", f"unknown tool: {name}")


def _is_exact(value: Any) -> bool:
    return isinstance(value, str) and value[:1].isdigit()
