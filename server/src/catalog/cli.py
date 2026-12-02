"""Console entry point."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

import typer

from catalog import __version__
from catalog.adapters.storage import build_storage
from catalog.core.canonical import canonical_bytes
from catalog.core.settings import Settings, load_settings

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="Deterministic document rendering with a published input contract.",
    context_settings={"help_option_names": ["-h", "--help"]},
)

config_app = typer.Typer(help="Inspect configuration.", no_args_is_help=True)
admin_app = typer.Typer(help="Operator commands.", no_args_is_help=True)
app.add_typer(config_app, name="config")
app.add_typer(admin_app, name="admin")

_NOT_YET = "not implemented yet"


def _fail(message: str, code: int = 4) -> None:
    typer.secho(message, fg=typer.colors.RED, err=True)
    raise typer.Exit(code)


def _run(coro):  # type: ignore[no-untyped-def]
    return asyncio.run(coro)


async def _database(settings: Settings):  # type: ignore[no-untyped-def]
    from catalog.db import Database

    if not settings.database_url:
        _fail("DATABASE_URL is required")
    return await Database.connect(settings.database_url)


@app.callback(invoke_without_command=True)
def main_callback(
    version: bool = typer.Option(False, "--version", help="Print the version and exit."),
) -> None:
    if version:
        settings = load_settings()
        typer.echo(f"catalog {__version__}")
        typer.echo(f"engine {settings.engine}")
        raise typer.Exit(0)


@app.command()
def serve(
    reload: bool = typer.Option(False, "--reload", help="Reload on source changes."),
    migrate: bool = typer.Option(False, "--migrate", help="Run migrations before serving."),
) -> None:
    """Run the API and the compile runner."""
    settings = load_settings()
    if problems := settings.validate_settings():
        for problem in problems:
            typer.secho(f"config: {problem}", fg=typer.colors.RED, err=True)
        raise typer.Exit(4)

    if migrate:
        _run(_migrate(settings))

    import uvicorn

    uvicorn.run(
        "catalog.api.http.app:create_app",
        factory=True,
        host=settings.listen,
        port=settings.port,
        reload=reload,
        proxy_headers=True,
        forwarded_allow_ips=settings.forwarded_allow_ips,
        access_log=False,
        log_config=None,
    )


@app.command()
def worker() -> None:
    """Run only the compile runner."""
    settings = load_settings()
    _run(_worker(settings))


async def _worker(settings: Settings) -> None:
    import contextlib

    from catalog.adapters.engine.typst import TypstEngine
    from catalog.domain.queue.runner import Runner

    db = await _database(settings)
    if db is None:
        return
    await db.migrate()
    runner = Runner(db, build_storage(settings), TypstEngine(version=settings.engine), settings)
    stop = asyncio.Event()
    try:
        await runner.run(stop)
    except KeyboardInterrupt:
        stop.set()
    finally:
        with contextlib.suppress(Exception):
            await db.close()


@app.command()
def migrate() -> None:
    """Apply database migrations."""
    _run(_migrate(load_settings()))


async def _migrate(settings: Settings) -> None:
    db = await _database(settings)
    if db is None:
        return
    applied = await db.migrate()
    await db.close()
    if applied:
        for name in applied:
            typer.echo(f"applied {name}")
    else:
        typer.echo("already up to date")


@app.command()
def publish(
    directory: Path = typer.Option(Path("."), "--dir", help="Template directory."),
    namespace: str = typer.Option("local", "--namespace", help="Namespace to publish under."),
    slug: str | None = typer.Option(None, "--slug", help="Defaults to the manifest name."),
) -> None:
    """Check and publish a template directory."""
    _run(_publish(load_settings(), directory, namespace, slug))


async def _publish(settings: Settings, directory: Path, namespace: str, slug: str | None) -> None:
    from catalog.adapters.engine.base import CompileError, CompileInput
    from catalog.adapters.engine.typst import TypstEngine
    from catalog.domain.registry import repository

    root = directory.resolve()
    if not (root / "catalog.json").is_file():
        _fail(f"no catalog.json in {root}")

    files = repository.read_tree(root)
    manifest = json.loads(files["catalog.json"])
    resolved_slug = slug or str(manifest.get("name", ""))
    if not resolved_slug:
        _fail("manifest has no name and --slug was not given")

    problems: list[str] = []
    for required in ("schema.json", "sample.json"):
        if required not in files:
            problems.append(f"missing {required}")

    sample: dict[str, Any] = {}
    if not problems:
        schema = json.loads(files["schema.json"])
        sample = json.loads(files["sample.json"])
        from jsonschema import Draft202012Validator

        try:
            Draft202012Validator.check_schema(schema)
        except Exception as exc:
            problems.append(f"schema is invalid: {exc}")
        else:
            errors = repository.validation_errors(schema, sample)
            problems.extend(f"sample: {error.pointer} {error.message}" for error in errors)

    if not problems:
        engine = TypstEngine(version=settings.engine)
        import shutil
        import tempfile

        workdir = Path(tempfile.mkdtemp(prefix="catalog-publish-"))
        try:
            for relative, data in files.items():
                target = workdir / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            try:
                await engine.compile(
                    CompileInput(
                        root=workdir,
                        entry=str(manifest.get("entry", "main.typ")),
                        data_json=canonical_bytes(sample),
                        format="pdf",
                        package_path=settings.package_path,
                    )
                )
            except CompileError as exc:
                problems.extend(
                    f"{item.file or 'template'}:{item.line or '?'} {item.message}"
                    for item in exc.diagnostics
                )
        finally:
            shutil.rmtree(workdir, ignore_errors=True)

    if problems:
        for problem in problems:
            typer.secho(f"error: {problem}", fg=typer.colors.RED, err=True)
        raise typer.Exit(2)

    from catalog.core.auth import OSS_ACCOUNT

    db = await _database(settings)
    if db is None:
        return
    await db.migrate()
    try:
        record = await repository.publish(
            db,
            build_storage(settings),
            account_id=OSS_ACCOUNT,
            namespace=namespace,
            slug=resolved_slug,
            directory=root,
            engine_id=TypstEngine(version=settings.engine).id(),
        )
    finally:
        await db.close()

    typer.secho(
        f"published {record.namespace}/{record.slug}@{record.version}", fg=typer.colors.GREEN
    )
    typer.echo(f"content_hash sha256:{record.content_hash.hex()}")


@app.command()
def render(
    reference: str = typer.Argument(..., help="namespace/slug, or a directory with --local."),
    data: Path = typer.Option(..., "-d", "--data", help="JSON data file."),
    output: Path = typer.Option(Path("out.pdf"), "-o", "--output", help="Output file."),
    format: str = typer.Option("pdf", "--format", help="pdf, svg or png."),
    template_version: str | None = typer.Option(None, "--template-version", help="Exact version."),
    channel: str = typer.Option("stable", "--channel", help="Channel to resolve."),
    local: bool = typer.Option(False, "--local", help="Compile locally, no server."),
    print_hash: bool = typer.Option(False, "--print-hash", help="Print only the artifact hash."),
    wait: float = typer.Option(300.0, "--wait", help="Seconds to wait for a remote render."),
) -> None:
    """Render a document."""
    if local:
        _run(_render_local(reference, data, output, format, print_hash, load_settings()))
    else:
        _run(
            _render_remote(
                reference, data, output, format, template_version, channel, wait, load_settings()
            )
        )


async def _render_local(
    directory: str,
    data: Path,
    output: Path,
    fmt: str,
    print_hash: bool,
    settings: Settings,
) -> None:
    import tempfile

    from catalog.adapters.engine.base import CompileError, CompileInput
    from catalog.adapters.engine.typst import TypstEngine
    from catalog.domain.registry import repository

    root = Path(directory).resolve()
    files = repository.read_tree(root)
    manifest = json.loads(files["catalog.json"]) if "catalog.json" in files else {}
    entry = str(manifest.get("entry", "main.typ"))
    payload = canonical_bytes(json.loads(data.read_text()))

    workdir = Path(tempfile.mkdtemp(prefix="catalog-local-"))
    target = output.resolve()
    try:
        for relative, blob in files.items():
            destination = workdir / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(blob)
        try:
            result = await TypstEngine(version=settings.engine).compile(
                CompileInput(
                    root=workdir,
                    entry=entry,
                    data_json=payload,
                    format=fmt,  # type: ignore[arg-type]
                    package_path=settings.package_path,
                )
            )
        except CompileError as exc:
            for item in exc.diagnostics:
                typer.secho(
                    f"{item.file or 'template'}:{item.line or '?'} {item.message}",
                    fg=typer.colors.RED,
                    err=True,
                )
            raise typer.Exit(2) from exc
    finally:
        import shutil

        shutil.rmtree(workdir, ignore_errors=True)

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(result.data)

    import hashlib

    digest = hashlib.sha256(result.data).hexdigest()
    if print_hash:
        typer.echo(f"sha256:{digest}")
    else:
        typer.echo(f"{target} {result.page_count} pages {len(result.data)} bytes")
        typer.echo(f"sha256:{digest}")


async def _render_remote(
    reference: str,
    data: Path,
    output: Path,
    fmt: str,
    version: str | None,
    channel: str,
    wait: float,
    settings: Settings,
) -> None:
    import os
    import time

    import httpx

    token = os.environ.get("CATALOG_API_KEY")
    if not token:
        _fail("CATALOG_API_KEY is required unless --local is used", code=3)

    base = settings.base_url or f"http://{settings.listen}:{settings.port}"
    body: dict[str, Any] = {
        "template": reference,
        "format": fmt,
        "data": json.loads(data.read_text()),
    }
    if version:
        body["version"] = version
    else:
        body["channel"] = channel

    headers = {"Authorization": f"Bearer {token}", "Prefer": f"wait={int(wait)}"}
    async with httpx.AsyncClient(base_url=base, timeout=wait + 30) as client:
        response = await client.post("/v1/renders", json=body, headers=headers)
        if response.status_code not in (200, 202):
            typer.secho(response.text, fg=typer.colors.RED, err=True)
            raise typer.Exit(2)

        payload = response.json()
        deadline = time.monotonic() + wait
        while payload.get("status") in ("queued", "running") and time.monotonic() < deadline:
            await asyncio.sleep(0.25)
            poll = await client.get(
                f"/v1/renders/{payload['id']}", headers={"Authorization": f"Bearer {token}"}
            )
            payload = poll.json()

        artifact = payload.get("artifact")
        if not artifact:
            typer.secho(json.dumps(payload, indent=2), err=True)
            raise typer.Exit(4)

        blob = await client.get(artifact["url"])
        blob.raise_for_status()
        output.write_bytes(blob.content)

    typer.echo(f"{output} {artifact['page_count']} pages {artifact['bytes']} bytes")
    typer.echo(f"sha256:{artifact['sha256']}")


@admin_app.command("bootstrap")
def bootstrap(
    name: str = typer.Option("bootstrap", "--name"),
    print_key: bool = typer.Option(False, "--print-key"),
) -> None:
    """Create an admin key for this instance."""
    _run(_bootstrap(load_settings(), name, print_key))


async def _bootstrap(settings: Settings, name: str, print_key: bool) -> None:
    from catalog.api.http.deps import pepper
    from catalog.core.auth import ALL_SCOPES, OSS_ACCOUNT, create_key

    db = await _database(settings)
    if db is None:
        return
    await db.migrate()
    token, row = await create_key(
        db,
        account_id=OSS_ACCOUNT,
        name=name,
        pepper=pepper(settings),
        scopes=ALL_SCOPES,
    )
    await db.close()
    typer.secho(f"created key {row['name']} ({row['prefix']})", fg=typer.colors.GREEN)
    if print_key:
        typer.echo(token)


@admin_app.command("reset-password")
def reset_password(
    email: str = typer.Option(..., "--email"),
    password: str | None = typer.Option(None, "--password", help="Prompt when omitted."),
) -> None:
    """Set a new password for an account."""
    _run(_reset_password(load_settings(), email, password))


async def _reset_password(settings: Settings, email: str, password: str | None) -> None:
    from catalog.core import auth

    resolved = (
        password
        if password is not None
        else str(typer.prompt("New password", hide_input=True, confirmation_prompt=True))
    )

    db = await _database(settings)
    if db is None:
        return
    hashed = auth.hash_password(resolved)
    result = await db.execute(
        "update users set password_hash = $2 where lower(email) = lower($1)", email, hashed
    )
    if result.endswith(" 0"):
        await db.close()
        _fail(f"no account for {email}")
    await db.execute(
        "delete from sessions where user_id = (select id from users where lower(email) = lower($1))",
        email,
    )
    await db.close()
    typer.secho(
        f"password updated for {email}; existing sessions signed out", fg=typer.colors.GREEN
    )


@config_app.command("check")
def config_check() -> None:
    """Validate configuration and report every problem at once."""
    settings = load_settings()
    problems = settings.validate_settings()
    if problems:
        for problem in problems:
            typer.secho(f"error: {problem}", fg=typer.colors.RED, err=True)
        raise typer.Exit(4)

    typer.secho("configuration ok", fg=typer.colors.GREEN)
    typer.echo(f"  listen      {settings.listen}:{settings.port}")
    typer.echo(f"  base_url    {settings.base_url or '(derived from request)'}")
    typer.echo(f"  storage     {settings.storage}")
    typer.echo(f"  queue       {settings.queue}")
    typer.echo(f"  engine      {settings.engine}")
    typer.echo(f"  auth        {settings.auth}")


@app.command()
def healthcheck(
    url: str = typer.Option("http://127.0.0.1:8080/healthz", "--url", help="Health URL."),
) -> None:
    """Exit 0 when the instance answers, 1 otherwise."""
    import urllib.error
    import urllib.request

    try:
        with urllib.request.urlopen(url, timeout=3) as response:
            if response.status == 200:
                raise typer.Exit(0)
    except (urllib.error.URLError, OSError) as exc:
        typer.secho(f"unhealthy: {exc}", err=True)
        raise typer.Exit(1) from exc
    raise typer.Exit(1)


@app.command()
def doctor() -> None:
    """Report what this build can render."""
    settings = load_settings()
    typer.echo(f"version     {__version__}")
    typer.echo(f"engines     {settings.engine}")
    typer.echo(f"image       {settings.image_digest}")
    typer.echo(f"data_dir    {settings.data_dir} (exists={Path(settings.data_dir).is_dir()})")


@app.command()
def backup() -> None:
    """Write a portable backup."""
    _fail(_NOT_YET)


@app.command()
def restore() -> None:
    """Restore from a backup."""
    _fail(_NOT_YET)


def main() -> None:
    app()


if __name__ == "__main__":
    sys.exit(main())
