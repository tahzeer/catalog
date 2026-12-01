# catalog (Python package)

The engine, registry, API, queue, and CLI. Installed as the `catalog` package.

```bash
cd server
uv sync --all-extras
uv run catalog --version
uv run pytest
```

See the repository root `README.md` for the project overview, and
`../docker-compose.yml` for deployment.

The web frontend lives in `../web` and is managed by npm, not by uv.
