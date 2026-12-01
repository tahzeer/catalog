"""Console entry point."""

from __future__ import annotations

import sys
from pathlib import Path

import typer

from catalog import __version__
from catalog.settings import load_settings

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="Deterministic document rendering with a published input contract.",
    context_settings={"help_option_names": ["-h", "--help"]},
)

_NOT_YET = "not implemented yet; see the roadmap for the phase that adds it"


def _fail(message: str, code: int = 4) -> None:
    typer.secho(message, fg=typer.colors.RED, err=True)
    raise typer.Exit(code)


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
    """Run the API, and the compile runner in the same process."""
    settings = load_settings()
    if problems := settings.validate_settings():
        for problem in problems:
            typer.secho(f"config: {problem}", fg=typer.colors.RED, err=True)
        raise typer.Exit(4)

    if migrate:
        _fail("migrations are not implemented yet; remove --migrate")

    import uvicorn

    uvicorn.run(
        "catalog.api.app:create_app",
        factory=True,
        host=settings.listen,
        port=settings.port,
        reload=reload,
        proxy_headers=True,
        forwarded_allow_ips=settings.forwarded_allow_ips,
        access_log=False,
        log_config=None,
    )


config_app = typer.Typer(help="Inspect configuration.", no_args_is_help=True)
app.add_typer(config_app, name="config")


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
    """Exit 0 when the instance answers, 1 otherwise. Used by container probes."""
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
def worker() -> None:
    """Run only the compile runner."""
    _fail(_NOT_YET)


@app.command()
def render() -> None:
    """Render a document."""
    _fail(_NOT_YET)


@app.command()
def publish() -> None:
    """Publish a template version."""
    _fail(_NOT_YET)


@app.command()
def migrate() -> None:
    """Apply database migrations."""
    _fail(_NOT_YET)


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
