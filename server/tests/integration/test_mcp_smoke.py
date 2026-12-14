from __future__ import annotations

import json
import os
from pathlib import Path

import httpx
import pytest

from catalog.adapters.storage.local import LocalStorage
from catalog.api.http.app import create_app
from catalog.core.auth import OSS_ACCOUNT, create_key
from catalog.core.runtime import reset as reset_runtime
from catalog.core.settings import Settings
from catalog.db import Database
from catalog.domain.registry import repository

pytestmark = pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL"),
    reason="TEST_DATABASE_URL is not set",
)

TEMPLATE = Path(__file__).parents[3] / "templates" / "invoice"
PEPPER = "test-secret"
TOOLS = {
    "list_templates",
    "get_template_schema",
    "validate_document_data",
    "render_document",
    "render_documents",
    "get_render",
    "get_batch",
}


@pytest.fixture
async def published(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CATALOG_RUNNER", "0")
    dsn = os.environ["TEST_DATABASE_URL"]
    db = await Database.connect(dsn, min_size=1, max_size=2)
    await db.execute("drop schema if exists public cascade")
    await db.execute("create schema public")
    await db.migrate()

    settings = Settings(
        **{
            "database_url": dsn,
            "data_dir": tmp_path,
            "signing_secret": PEPPER,
            "log_format": "text",
            "_env_file": None,
        }
    )
    storage = LocalStorage(tmp_path)
    record = await repository.publish(
        db,
        storage,
        account_id=OSS_ACCOUNT,
        namespace="local",
        slug="invoice",
        directory=TEMPLATE,
        engine_id="typst-test",
    )
    token, _row = await create_key(db, account_id=OSS_ACCOUNT, name="mcp", pepper=PEPPER)
    try:
        yield settings, token, record.version
    finally:
        await db.close()


def _rpc(method: str, params: dict | None = None, request_id: int = 1) -> dict:
    message: dict = {"jsonrpc": "2.0", "id": request_id, "method": method}
    if params is not None:
        message["params"] = params
    return message


def _headers(token: str | None) -> dict[str, str]:
    headers = {
        "Accept": "application/json, text/event-stream",
        "mcp-protocol-version": "2025-03-26",
    }
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _payload(result: dict) -> dict:
    structured = result.get("structuredContent")
    if isinstance(structured, dict):
        return structured
    text = result["content"][0]["text"]
    loaded = json.loads(text)
    assert isinstance(loaded, dict)
    return loaded


async def test_lists_tools_and_reads_the_invoice_schema(published) -> None:
    settings, token, version = published
    reset_runtime()
    app = create_app(settings)

    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            missing = await client.post("/mcp", headers=_headers(None), json=_rpc("tools/list"))
            assert missing.status_code == 401
            assert missing.json()["error"]["message"] == "unauthorized"

            unknown = await client.post(
                "/mcp",
                headers=_headers("cat_not-a-real-key"),
                json=_rpc("tools/list"),
            )
            assert unknown.status_code == 401
            assert unknown.json()["error"]["message"] == "unauthorized"

            listed = await client.post(
                "/mcp",
                headers=_headers(token),
                json=_rpc("tools/list"),
            )
            assert listed.status_code == 200, listed.text
            names = {tool["name"] for tool in listed.json()["result"]["tools"]}
            assert names == TOOLS

            called = await client.post(
                "/mcp",
                headers=_headers(token),
                json=_rpc(
                    "tools/call",
                    {
                        "name": "get_template_schema",
                        "arguments": {"template": "local/invoice", "version": version},
                    },
                    request_id=2,
                ),
            )
            assert called.status_code == 200, called.text
            body = _payload(called.json()["result"])
            assert body["template"] == "local/invoice"
            assert body["version"] == version
            assert body["schema"]["type"] == "object"
            assert "number" in body["sample"]
