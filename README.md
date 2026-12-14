# Catalog

[![CI](https://github.com/tahzeer/catalog/actions/workflows/ci.yml/badge.svg)](https://github.com/tahzeer/catalog/actions/workflows/ci.yml)

Deterministic documents from a published contract.

Catalog is a self-hosted registry of versioned document templates. Each version
publishes the JSON Schema its data has to satisfy, the renderer refuses anything
that does not match, and the same inputs produce the same bytes.

![The template gallery on a demo instance: five templates, each showing its compiled sample, latest version, and page measure](docs/screens/gallery.png)

## What it does

- `GET /v1/templates/{ns}/{slug}/versions/{version}/schema` returns JSON Schema 2020-12.
- `POST /v1/validate` checks data without compiling anything.
- `POST /v1/renders` turns valid data into PDF, SVG or PNG.
- `POST /mcp` exposes the same operations to agents as seven tools.
- The dashboard is a gallery of compiled pages, a template editor with live preview, publishing, a render log and API keys.

## Run it

Requirements: Docker.

```bash
git clone https://github.com/tahzeer/catalog
cd catalog
docker compose up -d
```

Open `http://localhost:8080` and create the owner account. Keys for scripts and
agents are created under Settings.

## The dashboard

The editor keeps the package files in tabs and compiles them on the server with
the pinned binary, so the preview is the document you would publish.

![The template editor: catalog, schema, sample and source tabs beside a compiled page preview](docs/screens/editor.png)

A version is immutable, so the detail page resolves one version at a time: its
rendered sample, its channels, its schema, and the hash of the package that
produced it.

![The template detail page: rendered sample, channels, and the schema for the selected version](docs/screens/detail.png)

Every render is a row in the job log, with its format, status, page count, cache
result and creation time.

![The render log: six jobs with format, status, pages, cache result and creation time](docs/screens/renders.png)

Settings reports the build, the engine, storage and queue, and issues the API
keys that scripts and agents use.

![Settings: instance facts, the MCP connection guide and two API keys](docs/screens/settings.png)

## Develop it

Requirements: Python 3.12, [uv](https://docs.astral.sh/uv/), Node 22, Docker, and
Typst 0.13.1 on `PATH` for local renders.

```bash
cp .env.example .env
docker compose -f docker-compose.dev.yml up -d    # postgres

make install                                      # uv sync
cd server && uv run catalog serve --reload

cd web && npm install && npm run dev              # second terminal
```

Checks:

```bash
make test        # unit tests
make check       # ruff, pyright, pytest
```

Integration tests run against a real database and a real compiler:

```bash
TEST_DATABASE_URL=postgresql://catalog:catalog@127.0.0.1:5432/catalog make test-integration
```

## Docs

- [`docs/TECHNICAL.md`](docs/TECHNICAL.md): the pipeline, job model, determinism, API surface, and configuration.
- [`docs/adr/`](docs/adr/): decisions and what they cost.
- [`AGENTS.md`](AGENTS.md): invariants and conventions for coding agents.
- [`server/README.md`](server/README.md): the Python package.
- [`web/README.md`](web/README.md): the dashboard.
- The instance serves its MCP connection guide at `/mcp.txt`.

## License

Apache-2.0. See [`LICENSE`](LICENSE).
