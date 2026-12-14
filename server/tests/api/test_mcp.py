from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from catalog.api.http.app import create_app
from catalog.core.runtime import reset as reset_runtime
from catalog.core.settings import Settings

GUIDE = Path(__file__).parents[3] / "web" / "static" / "mcp.txt"


def client() -> TestClient:
    reset_runtime()
    app = create_app(
        Settings(
            **{
                "database_url": "postgresql://catalog:catalog@127.0.0.1:1/catalog",
                "log_format": "text",
                "_env_file": None,
            }
        )  # type: ignore[arg-type]
    )
    return TestClient(app)


def test_mcp_without_a_key_is_unauthorized() -> None:
    response = client().post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    )
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    body = response.json()
    assert body["jsonrpc"] == "2.0"
    assert body["error"]["code"] == -32001
    assert body["error"]["message"] == "unauthorized"


def test_mcp_with_an_unknown_key_is_unauthorized() -> None:
    response = client().post(
        "/mcp",
        headers={"Authorization": "Bearer cat_not-a-real-key"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    )
    assert response.status_code == 401
    assert response.json()["error"]["message"] == "unauthorized"


def test_connection_guide_names_the_shipped_template() -> None:
    text = GUIDE.read_text(encoding="utf-8")
    assert "local/invoice" in text
    assert "local/resume" not in text
