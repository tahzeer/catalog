# Catalog

Deterministic document rendering, with a real input contract.

Send JSON. Get a PDF. Find out what was missing before the document is wrong.

Status: **spec v0.2**, nothing implemented yet. Target: self-hosted `v0.1.0`.

## The one-liner

> Catalog is a registry of versioned document templates. Every version publishes a JSON Schema for the data it expects. Clients validate against it, then render deterministically over an API, a CLI, or MCP.

## Why this exists

Document generation today is either closed SaaS or a pile of HTML-to-PDF glue. In both cases the input contract is implicit: you find out a field is wrong when the document renders badly, or when a customer complains.

Catalog makes the contract explicit and machine-readable:

- `GET /v1/templates/:ns/:slug/versions/:v/schema` returns JSON Schema.
- `POST /v1/validate` checks data without rendering.
- `POST /v1/renders` renders only valid data.
- Same template version + same data + same engine version = same bytes.

Agents can discover templates, read their schemas, fill them, and render. Humans can do the same from a CLI.

## The 60-second demo

```
$ catalog render acme/invoice@2.1.0 -d bad.json
error: data does not match schema (2 fields)
  /buyer/tax_id       required    missing required field
  /lines/0/quantity   minimum     must be >= 1

$ catalog render acme/invoice@2.1.0 -d good.json -o invoice.pdf
invoice.pdf  3 pages  48213 bytes  sha256:9f2c...

$ catalog render acme/invoice@2.1.0 -d good.json --print-hash
sha256:9f2c4a17...
```

Run the last command on your laptop and on your server. Same string. That is the product.

## Try it

```bash
git clone https://github.com/tahzeer/catalog
cd catalog
docker compose up -d
docker compose exec catalog catalog admin bootstrap --print-key
```

Two containers, no external services, no egress required. Then:

```bash
export CATALOG_API_KEY=cat_...
curl -s localhost:8080/v1/templates | jq
open http://localhost:8080
```

Put your own reverse proxy in front for anything public. The app binds to
loopback by default, so it is not exposed until you decide it should be. Set
`FORWARDED_ALLOW_IPS` to the proxy address, or the app will ignore
`X-Forwarded-*` and generate http links behind https.

## Principles

1. **Deterministic by default.** Pinned compiler, pinned fonts, no clock, no network.
2. **Contracts before pixels.** The schema is the product surface, not the template file.
3. **Immutable versions.** Publish once; fix forward with a new version; yank without deleting.
4. **Open format.** Templates are text, diffable, and portable. No lock-in.
5. **Boring operations.** One image, one database. No browser fleet, no LibreOffice, no message broker.

## Non-goals (v1)

- DOCX / XLSX / PPTX output. PDF, SVG, PNG only.
- WYSIWYG editor.
- Arbitrary user code in templates.
- AI in the render path. AI may author templates; it never runs during render.
- Accounts, billing, and multi-tenancy. Those live in a separate hosted product.
- Kubernetes, Helm, Terraform. Compose is the only supported deployment.

## How it works

```
POST /v1/renders  { template, version, data }
  -> validate against schema        (cheap, always first)
  -> canonicalize + hash            (cache key)
  -> cache hit?  return artifact
  -> insert job row, worker claims with FOR UPDATE SKIP LOCKED
  -> compile in a sandboxed typst subprocess
  -> store artifact, record usage
  -> return 200, or 202 with a handle if the caller's wait budget expired
```

Everything is a job. "Sync" is just waiting for the row.

## Repository layout

```
catalog/
  server/          # engine, registry, api, queue, cli. uv owns this
  web/             # static gallery + schema viewer. npm owns this
  templates/       # first-party templates: invoice, exp-resume, receipt, statement
  packages/        # vendored Typst packages, pinned by version
  docs/adr/        # architecture decision records
  docker-compose.yml
  docker-compose.dev.yml
  Dockerfile
```

Two toolchains, one container. `uv` never sees `web/`, `npm` never sees `server/`.

## Docs

- [`docs/TECHNICAL.md`](docs/TECHNICAL.md): process model, render pipeline, job model, API surface, security and configuration.
- [`docs/SECURITY.md`](docs/SECURITY.md): threat model, isolation profiles, and how to report a vulnerability.
- [`docs/adr/`](docs/adr/): architecture decision records.

## Name

`catalog` is the engine and OSS project name. Any hosted product needs a separate brand. Keep the engine name stable so the OSS core survives a rebrand.

## License

Apache-2.0.
