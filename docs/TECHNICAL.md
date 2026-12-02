# Technical overview

Catalog takes JSON and returns a document. A template version publishes a JSON
Schema for the data it accepts, and the renderer refuses to run until the data
matches. Same template, data, format, engine and fonts produce the same bytes.

This file describes how the system is put together. It is not a tutorial. The
long-form specification lives with the maintainer, not in this repository;
architecture decisions live in [`adr/`](adr/).

Current state: **phase 0**. The primitives are implemented, the engine and the
registry are not. See [Status](#status) at the end.

## Process model

One image, three entrypoints.

```
catalog serve     API, compile runner, static web
catalog worker    compile runner only
catalog render    local render, no server
```

```mermaid
flowchart LR
  subgraph clients[Clients]
    web[Browser]
    cli[CLI]
    agent[MCP client]
  end

  api["catalog serve<br/>API + runner + static web"]
  worker["catalog worker<br/>runner only"]
  db[("Postgres<br/>metadata, jobs, cache")]
  vol[("Volume<br/>blobs, artifacts")]

  web --> api
  cli --> api
  agent --> api
  api --> db
  api --> vol
  worker --> db
  worker --> vol
```

`serve` and `worker` are the same code. `worker` exists so a deployment that
accepts templates it did not write can run compiles in a container with no
inbound traffic and no network route.

Everything is one Python package. There is no separate engine service, no
broker, and no object store in the default deployment.

## Dependencies

| Component | Role |
|---|---|
| FastAPI | HTTP API, OpenAPI, dependency injection |
| Postgres 16 | metadata, job queue, cache index |
| Typst | the compiler, invoked as a subprocess |
| Local volume or S3 | template blobs and rendered artifacts |
| Vendored Typst packages | `packages/`, passed with `--package-path` |
| SvelteKit (static) | gallery and schema viewer, served by FastAPI |

There is no Redis and no message broker. Storage defaults to a local volume and
can switch to any S3-compatible endpoint; both implement the same interface.

## Render pipeline

```mermaid
flowchart TD
  A["POST /v1/renders"] --> B{"Resolve version or channel"}
  B --> C{"Validate against schema"}
  C -->|invalid| E["422 with JSON Pointers"]
  C -->|valid| D["Canonicalize data"]
  D --> F["Hash: version, data, format, engine, options"]
  F --> G{"Cache hit"}
  G -->|yes| H["Return artifact"]
  G -->|no| I["Insert job row"]
  I --> J["Runner claims with SKIP LOCKED"]
  J --> K["Compile in a Typst subprocess"]
  K --> L["Store artifact"]
  L --> M["Record usage"]
  M --> H
```

1. **Resolve.** Template and either an exact version or a channel
   (`latest`, `stable`, `beta`). Resolution happens once and is recorded.
2. **Validate.** JSON Schema 2020-12. All errors returned with JSON Pointers.
   Cheap, always first, never charges.
3. **Canonicalize.** Sorted keys, no whitespace, integral floats collapsed to
   integers, NaN rejected.
4. **Hash.** `sha256(version_content_hash, data_hash, format, engine_id,
   options_hash)`, every field length framed.
5. **Cache.** Lookup in Postgres, not a filesystem walk and not a HEAD request.
6. **Compile.** Typst as a subprocess with a pinned binary, a pinned font set,
   `--root` set to the unpacked version, and no network.
7. **Store.** Content addressed by SHA256. Identical output shares storage.

## The job model

Every render is a row. "Sync" is not a mechanism, it is waiting for the row.

A caller sets a budget:

```
Prefer: wait=30
Prefer: wait=0
Prefer: respond-async
```

The server waits up to the budget. Finished means `200` with the artifact.
Still running means `202` with `Location` and `Retry-After`. A slow document is
never a `504`.

```mermaid
sequenceDiagram
  autonumber
  participant C as Client
  participant A as API
  participant Q as Postgres
  participant W as Runner

  C->>A: POST /v1/renders (Prefer: wait=30)
  A->>Q: validate, canonicalize, hash, cache lookup

  alt cache hit
    Q-->>A: existing artifact
    A-->>C: 200 with artifact
  else cache miss
    A->>Q: insert job, then NOTIFY catalog_jobs
    Q-->>W: wake
    W->>Q: claim with SKIP LOCKED
    W->>W: compile

    alt finished inside the budget
      W->>Q: mark succeeded
      A-->>C: 200 with artifact
    else budget expired
      A-->>C: 202 + Location + Retry-After
      C->>A: GET /v1/renders/{id}
      A-->>C: 200 once the runner finishes
    end
  end
```

Queue mechanics:

```sql
select id from renders
 where status = 'queued'
 order by created_at
 for update skip locked
 limit 1;
```

`LISTEN catalog_jobs` wakes the runner instead of polling. A one second fallback
poll covers missed notifications.

Crash recovery runs on a timer and on boot, in two statements: requeue stale
rows that still have attempts left, and mark the rest `failed`. Without the
second statement a job that exhausts its retries sits in `running` forever.

```mermaid
stateDiagram-v2
  [*] --> queued
  queued --> running: runner claims
  queued --> canceled: client cancels
  running --> succeeded: artifact stored
  running --> failed: compile error or timeout
  running --> queued: heartbeat expired, attempts left
  running --> failed: heartbeat expired, attempts exhausted
  succeeded --> [*]
  failed --> [*]
  canceled --> [*]
```

## Determinism

Byte identity is a tested claim, not a slogan. The scope is engine version plus
font set, per format, per architecture. It is not promised across engine
versions.

Rules that make it hold:

- The Typst binary is pinned by version and checksum.
- Fonts are bundled and pinned by SHA256, and system fonts are removed from the
  image so there is no fallback path.
- `SOURCE_DATE_EPOCH` is a fixed constant. It is never the publish timestamp,
  which differs per publish and would make identical content differ.
- Locale and timezone are fixed.
- Templates may not read the clock or unseeded randomness. Publish rejects it.
- The network is removed at the container level, not by convention.

Verification runs in CI on two runners, for PDF, SVG and PNG, plus a separate
cross-architecture job. A single machine comparing two renders proves nothing.

## Storage

Content addressed by SHA256 on a local volume.

```
/var/lib/catalog/
  artifacts/<sha256>        rendered output
  blobs/<content-hash>/     unpacked template source
  source/<sha256>.zip       the archive exactly as uploaded
```

The upload is stored verbatim so `GET .../source` is byte identical to what was
published. Re-zipping the unpacked tree would not be.

Downloads use HMAC signed URLs with a 10 minute TTL. There is no object store to
provide presigned URLs, so the app signs them.

## API surface

```
POST /v1/auth/setup               create the owner account, once
POST /v1/auth/login               email and password, sets a session cookie
POST /v1/auth/logout
GET  /v1/auth/state               setup required, and who is signed in
GET  /v1/auth/me
GET  /v1/keys                     list, create, revoke
POST /v1/renders                  one document
POST /v1/renders/batch            many, one template and many payloads
GET  /v1/renders                  list
GET  /v1/renders/{id}             status
GET  /v1/renders/batch/{id}       batch status
GET  /v1/renders/{id}/artifact    302 to signed bytes
GET  /v1/renders/batch/{id}/archive
GET  /v1/artifacts/{sha256}       signed download
POST /v1/validate                 schema check, no compile
GET  /v1/templates                list and search
GET  /v1/templates/{ns}/{slug}    template, channels and versions
GET  /v1/templates/{ns}/{slug}/versions
GET  /v1/templates/{ns}/{slug}/versions/{version}
GET  /v1/templates/{ns}/{slug}/versions/{version}/schema
GET  /v1/templates/{ns}/{slug}/files                  editable text files
GET  /v1/templates/{ns}/{slug}/versions/{version}/source
POST /v1/templates/{ns}/{slug}/versions               publish a package as json
POST /v1/templates/{ns}/{slug}/versions/{version}/yank
PATCH /v1/templates/{ns}/{slug}
DELETE /v1/templates/{ns}/{slug}
POST /v1/preview                  compile a candidate package, return svg
PATCH /v1/templates/{ns}/{slug}
DELETE /v1/templates/{ns}/{slug}
POST /v1/templates/{ns}/{slug}/versions/{version}/yank
GET  /v1/meta                     version, engines, digest
GET  /healthz                     liveness, no dependencies
GET  /readyz                      readiness, checks Postgres
POST /mcp                         MCP over Streamable HTTP
```

Two rules that keep the surface honest:

- **Path scopes ownership.** Versions are owned by a template, so publishing is
  path scoped. Renders are owned by the account, so they are flat and take the
  template in the body.
- **A slow render is a `202`.** Never an error.

## Security model

A template is code in a limited language, so the question is what a hostile or
model-generated template can do.

| Threat | Control |
|---|---|
| Reading host files | `--root`, non-root user, read-only root |
| Network exfiltration | hardened mode runs the worker on an internal network with no route off the host |
| Fork and CPU bombs | PID limit, CPU quota, wall clock |
| Huge output | page cap, byte cap, fail closed |
| Zip bombs on publish | streaming limits on size, entry count, ratio |
| Path traversal in a package | absolute, `..` and backslash names rejected |
| Symlink escape | symlinks and special files rejected |
| Artifact enumeration | signed URLs, unguessable digest, short TTL |
| XSS in the dashboard | template text is never rendered as HTML |
| XSS via published assets | assets are served inside a zip, never inline |

Two isolation profiles:

- **Trusted.** Compile runs in the API process with flags and rlimits. Correct
  when every template author is you.
- **Hardened.** Compile runs in `catalog worker` on an internal network with no
  egress. Use it for templates you did not write.

Neither is a kernel sandbox, and the security policy says so rather than implying
otherwise.

Publishing accepts a user-supplied zip, so extraction is streamed with limits
applied as bytes arrive. Limits applied after extraction have already lost.

## Configuration

Everything is environment driven and validated in one pass at startup, so a
misconfigured install reports every problem at once instead of one per restart.

See [`.env.example`](../.env.example) for the full list. The values that change
behaviour most:

| Variable | Default | Effect |
|---|---|---|
| `CATALOG_LISTEN` | `127.0.0.1` | bind address inside the container |
| `CATALOG_PORT` | `8080` | published host port |
| `CATALOG_WORKERS` | `2` | concurrent compiles |
| `CATALOG_DEFAULT_WAIT` | `30` | seconds before a render returns `202` |
| `CATALOG_MAX_PAGES` | `50` | per document |
| `CATALOG_RETENTION_DAYS` | `7` | artifact lifetime |
| `CATALOG_STORAGE` | `local` | `local` or `s3` |
| `CATALOG_PACKAGE_DIR` | `/app/packages` | vendored Typst packages |
| `CATALOG_S3_ENDPOINT` | unset | required when storage is s3 |
| `CATALOG_AUTH` | `required` | refuses to be `disabled` on a public bind |

## Telemetry

OpenTelemetry, inert until `CATALOG_OTEL_ENDPOINT` is set. Nothing leaves the
box by default.

One trace per render, with `queue_wait` as its own span. That span is the
difference between knowing a render is slow and knowing why.

Metrics never carry template, version, account, or render id as a label. Those
are unbounded and would explode the time series count.

Logs are JSON with ids, counts and timings. No payloads, no document text.

## Repository layout

```
catalog/
  server/        the python package
  web/           static gallery and schema viewer
  templates/     first-party templates
  docs/          this file, the security policy, ADRs
  Dockerfile
  docker-compose.yml
  docker-compose.dev.yml
```

Inside `server/src/catalog/` the layers are explicit, outermost last:

```
core/            settings, errors, ids, canonical, hashing, logging, auth
db.py            the database handle, with migrations/ beside it
adapters/        external systems: engine/ (Typst), storage/ (files)
domain/          rules: registry/, renders/, queue/
api/http/        transport: app, dependencies, routes
api/mcp/         transport: the fastmcp server
cli.py           the other entrypoint
```

A module may import from a layer above it and never from one below. `core` imports
nothing from the package; `api` may import from everything.

`server/` is managed by uv, `web/` by npm. Neither toolchain reaches into the
other.

## Authentication

Two kinds of caller, one principal.

- **People** sign in with email and password. Passwords are argon2id, sessions are a random token stored as a SHA256 hash with a 30 day expiry, and the cookie is HttpOnly and SameSite=Lax, Secure when the base URL is https.
- **Machines** use an API key. Keys are created in the dashboard, shown once, stored as a hash, and revoked without a restart.
- The first run creates the owner and then closes signup. There is no email verification and no password reset by mail; a forgotten password is reset from the CLI.

There is no OAuth and no hosted identity provider. A self-hosted install must work with no network, so the identity lives in the same Postgres as everything else.

## The web app

SvelteKit with the static adapter, Tailwind v4, served by FastAPI from the image.

The editor writes the package in the browser and asks the server to compile it.
A browser-side Typst build would be faster, but it would be a second compiler
version, and a preview that disagrees with the published artifact is worse than
a slow one. `POST /v1/preview` runs the same pinned binary as a real render and
returns page one as SVG.

## Development

```bash
make install      # uv sync --all-extras
make dev          # postgres in docker
make check        # ruff, pyright, pytest
```

The API runs on the host with `cd server && uv run catalog serve --reload`. The
web dev server proxies `/v1` to it. Containers are for running the product, not
for developing it.

## Status

| Area | State |
|---|---|
| Configuration, errors, ids, canonical JSON, hashing, logging | implemented |
| CLI: `serve`, `migrate`, `publish`, `render`, `admin bootstrap`, `config check` | implemented |
| HTTP: health, readiness, meta, templates, validate, renders, artifacts | implemented |
| Engine adapter, diagnostics, determinism harness | implemented except the two-runner CI job |
| Schema, migrations, render journal, cache | implemented |
| Batch endpoints | implemented |
| Storage adapters: local volume, S3 via MinIO SDK | implemented |
| MCP server (fastmcp, seven tools) | implemented |
| Web: sign in, first-run setup, gallery, editor with live preview, publish, render log, keys | implemented |
| Local auth: owner account, sessions, password hashing | implemented |
| Yank, key management over HTTP, template writes | planned |

Anything marked planned fails with a clear message rather than pretending to
work.
