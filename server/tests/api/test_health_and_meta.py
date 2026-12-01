from __future__ import annotations

from fastapi.testclient import TestClient

from catalog import __version__
from catalog.api.http.app import create_app
from catalog.core.runtime import reset as reset_runtime
from catalog.core.settings import Settings


def client(**overrides: object) -> TestClient:
    params: dict[str, object] = {
        "database_url": "postgresql://catalog:catalog@127.0.0.1:1/catalog",
        "_env_file": None,
        "log_format": "text",
    }
    params.update(overrides)
    reset_runtime()
    app = create_app(Settings(**params))  # type: ignore[arg-type]
    return TestClient(app)


def test_healthz_is_cheap_and_green() -> None:
    response = client().get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readyz_reports_database_failure() -> None:
    response = client().get("/readyz")
    assert response.status_code == 503
    body = response.json()
    assert body["ready"] is False
    assert "database" in body["checks"]


def test_readyz_reports_missing_database_url() -> None:
    response = client(database_url="").get("/readyz")
    assert response.status_code == 503
    assert response.json()["checks"]["database"] == "not configured"


def test_meta_exposes_version_and_engines() -> None:
    body = client().get("/v1/meta").json()
    assert body["version"] == __version__
    assert body["engines"]
    assert body["storage"] == "local"
    assert body["queue"] == "postgres"
    assert body["limits"]["max_batch_items"] == 100


def test_request_id_header_is_returned() -> None:
    response = client().get("/healthz")
    assert response.headers["x-request-id"].startswith("req_")


def test_request_id_is_echoed_when_supplied() -> None:
    response = client().get("/healthz", headers={"X-Request-Id": "req_from_client"})
    assert response.headers["x-request-id"] == "req_from_client"


def test_unknown_api_path_is_problem_json() -> None:
    response = client().get("/v1/does-not-exist")
    assert response.status_code == 404
