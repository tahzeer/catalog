from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

from catalog.adapters.engine.typst import TypstEngine
from catalog.adapters.storage.local import LocalStorage
from catalog.core.errors import CatalogError
from catalog.core.settings import Settings
from catalog.db import Database
from catalog.domain.queue.runner import Runner
from catalog.domain.registry import repository
from catalog.domain.renders import service

pytestmark = [
    pytest.mark.skipif(
        not os.environ.get("TEST_DATABASE_URL"),
        reason="TEST_DATABASE_URL is not set",
    ),
    pytest.mark.skipif(shutil.which("typst") is None, reason="typst not installed"),
]

TEMPLATE = Path(__file__).parents[3] / "templates" / "invoice"
ACCOUNT = "00000000-0000-7000-8000-000000000001"


@pytest.fixture
async def env(tmp_path: Path):
    dsn = os.environ["TEST_DATABASE_URL"]
    db = await Database.connect(dsn, min_size=1, max_size=4)
    await db.execute("drop schema if exists public cascade")
    await db.execute("create schema public")
    await db.migrate()

    settings = Settings(
        **{
            "database_url": dsn,
            "data_dir": tmp_path,
            "signing_secret": "test-secret",
            "log_format": "text",
            "_env_file": None,
        }
    )
    storage = LocalStorage(tmp_path)
    record = await repository.publish(
        db,
        storage,
        account_id=ACCOUNT,
        namespace="local",
        slug="invoice",
        directory=TEMPLATE,
        engine_id="typst-test",
    )
    runner = Runner(db, storage, TypstEngine(version="test"), settings)
    try:
        yield db, storage, settings, runner, record.version
    finally:
        await db.close()


def sample() -> dict:
    return json.loads((TEMPLATE / "sample.json").read_text())


def request(version: str, **overrides) -> service.RenderRequest:
    payload = {"template": "local/invoice", "version": version, "data": sample()}
    payload.update(overrides)
    return service.RenderRequest(**payload)


async def test_publish_render_and_cache(env) -> None:
    db, storage, settings, runner, published = env

    prepared = await service.prepare(
        db, storage, settings, account_id=ACCOUNT, api_key_id=None, request=request(published)
    )
    assert prepared.status == "queued"
    assert prepared.cache_hit is False

    assert await runner.run_once() is True

    row = await service.fetch(db, prepared.id)
    assert row is not None
    assert row["status"] == "succeeded"
    assert row["page_count"] == 1
    assert bytes(row["artifact_sha256"]) != b""

    again = await service.prepare(
        db, storage, settings, account_id=ACCOUNT, api_key_id=None, request=request(published)
    )
    assert again.cache_hit is True
    assert again.status == "succeeded"


async def test_payload_difference_breaks_the_cache(env) -> None:
    db, storage, settings, runner, published = env
    first = await service.prepare(
        db, storage, settings, account_id=ACCOUNT, api_key_id=None, request=request(published)
    )
    await runner.run_once()

    other = sample()
    other["number"] = "INV-OTHER"
    second = await service.prepare(
        db,
        storage,
        settings,
        account_id=ACCOUNT,
        api_key_id=None,
        request=request(published, data=other),
    )

    assert first.content_hash != second.content_hash
    assert second.cache_hit is False


async def test_invalid_data_is_rejected_before_a_job(env) -> None:
    db, storage, settings, _, published = env
    bad = sample()
    bad["lines"] = [{"description": "x", "quantity": 0, "unit_amount_minor": 1}]

    with pytest.raises(CatalogError) as caught:
        await service.prepare(
            db,
            storage,
            settings,
            account_id=ACCOUNT,
            api_key_id=None,
            request=request(published, data=bad),
        )

    assert caught.value.code == "schema-invalid"
    assert caught.value.errors
    count = await db.fetchval("select count(*) from renders")
    assert count == 0


async def test_batch_is_all_or_nothing(env) -> None:
    db, storage, settings, _, published = env
    good = sample()
    bad = sample()
    bad["lines"] = []

    with pytest.raises(CatalogError):
        await service.prepare_batch(
            db,
            storage,
            settings,
            account_id=ACCOUNT,
            api_key_id=None,
            request=request(published),
            items=[{"data": good}, {"data": bad}],
        )

    assert await db.fetchval("select count(*) from batches") == 0
    assert await db.fetchval("select count(*) from renders") == 0


async def test_batch_completes_and_reports(env) -> None:
    db, storage, settings, runner, published = env
    items = []
    for index in range(3):
        payload = sample()
        payload["number"] = f"INV-{index}"
        items.append({"data": payload})

    batch_id, prepared = await service.prepare_batch(
        db,
        storage,
        settings,
        account_id=ACCOUNT,
        api_key_id=None,
        request=request(published),
        items=items,
    )
    assert len(prepared) == 3

    for _ in range(3):
        await runner.run_once()

    public = await service.to_public_batch(db, batch_id, settings=settings, base_url="http://test")
    assert public["status"] == "completed"
    assert public["succeeded"] == 3
    assert public["failed"] == 0


async def test_recovery_fails_exhausted_jobs(env) -> None:
    db, storage, settings, runner, published = env
    prepared = await service.prepare(
        db, storage, settings, account_id=ACCOUNT, api_key_id=None, request=request(published)
    )
    await db.execute(
        """
        update renders
           set status = 'running', attempts = 3,
               heartbeat_at = now() - interval '5 minutes'
         where id = $1
        """,
        prepared.id,
    )

    requeued, failed = await runner.recover()

    row = await service.fetch(db, prepared.id)
    assert row is not None
    assert row["status"] == "failed"
    assert row["error"] is not None
    assert requeued == 0
    assert failed == 1


async def test_recovery_requeues_what_has_attempts_left(env) -> None:
    db, storage, settings, runner, published = env
    prepared = await service.prepare(
        db, storage, settings, account_id=ACCOUNT, api_key_id=None, request=request(published)
    )
    await db.execute(
        """
        update renders
           set status = 'running', attempts = 1,
               heartbeat_at = now() - interval '5 minutes'
         where id = $1
        """,
        prepared.id,
    )

    requeued, failed = await runner.recover()

    row = await service.fetch(db, prepared.id)
    assert row is not None
    assert row["status"] == "queued"
    assert requeued == 1
    assert failed == 0
