# Technical reference

Numbers, limits, and the shape of a request. Decisions that are expensive to
reverse live in [`docs/adr/`](adr/README.md).

## Decisions

| ADR | Rule |
|---|---|
| [0001](adr/0001-compiler-ships-with-the-server.md) | Typst 0.13.1 ships in the image and runs as a subprocess |
| [0002](adr/0002-postgres-is-the-queue.md) | The `renders` table is the queue |
| [0003](adr/0003-render-is-a-job.md) | One execution path. `200` or `202`, never `504` |
| [0004](adr/0004-length-framed-content-hash.md) | Cache key is length-framed and includes `format` |
| [0005](adr/0005-schema-before-a-job.md) | Schema failure inserts no job. Channels resolve in Python |
| [0006](adr/0006-one-principal.md) | A session and an API key are one principal |
| [0007](adr/0007-dashboard-does-not-compile.md) | Preview compiles on the server |

## At a glance

| Measure | Value |
|---|---|
| HTTP routes | 30, plus `POST /mcp` |
| Tables | 16, in 2 migrations |
| Pool | asyncpg, 1 to 10 connections |
| Compile concurrency | 2 (`CATALOG_WORKERS`) |
| Claim | `FOR UPDATE SKIP LOCKED`, 1 row |
| Recovery | heartbeat older than 2 minutes, 3 attempts |
| Sync wait | 30 s default, 120 s cap, poll 10 ms to 200 ms |

| Dependency | Version |
|---|---|
| Python | 3.12 |
| FastAPI | 0.165 |
| Pydantic | 2.14 |
| asyncpg | 0.32 |
| jsonschema | 4.26 |
| structlog | 26.1 |
| argon2-cffi | 25.1 |
| fastmcp | 4.2.6 |
| pypdf | 7.2 |
| Postgres | 16 |
| Typst | 0.13.1, pinned |
| SvelteKit | 3.4 |
| Svelte | 5.59 |
| Vite | 8.4 |
| Tailwind | 4.3 |

## Process model

One image, three entrypoints. The engine and the server ship together because the
determinism claim depends on the compiler binary, and two release trains would
drift.

```
catalog serve     API, compile runner, static dashboard
catalog worker    runner only, used where templates are untrusted
catalog render    one compile, no server, no database
```

`serve` and `worker` run the same loop from `domain/queue/runner.py`. The API is
stateless apart from Postgres; the process holds a connection pool (asyncpg,
1 to 10 connections), a storage adapter, and one runner task.

Concurrency inside a process is bounded by a semaphore of `CATALOG_WORKERS`
(default 2). Compilation is `asyncio.create_subprocess_exec`, so the event loop
stays free while Typst works. Nothing in the request path blocks on CPU.

Layered imports: `core` imports nothing from the package, `adapters` and
`domain` sit above it, `api` may import everything. `api/http` and `api/mcp` are
the two transports over the same domain services.

## Render pipeline

```
authenticate -> resolve version -> validate schema -> canonicalize
  -> content hash -> cache lookup -> insert job -> notify runner
  -> compile in subprocess -> store artifact -> record usage -> respond
```

1. **Resolve.** Exact version, or a channel (`latest`, `stable`, `beta`)
   resolved once and recorded on the row. Channels are computed in Python, not
   SQL, because semver ordering is not lexicographic.
2. **Validate.** JSON Schema 2020-12 via `jsonschema`. Every failure is reported
   with a JSON Pointer, a keyword, and a message. No compile is started, and no
   job row is created, until validation passes.
3. **Canonicalize.** Object keys sorted, no insignificant whitespace, integral
   floats collapsed to integers, non-finite numbers rejected. Two payloads that
   differ only in key order hash identically.
4. **Hash.** The cache key is

   ```
   sha256( framed("catalog/v1"), framed(version_content_hash),
           framed(sha256(canonical_data)), framed(format),
           framed(engine_id), framed(sha256(canonical_options)) )
   ```

   Each field is length-prefixed with a 4-byte big-endian length, so adjacent
   fields cannot collide (`"ab"+"c"` versus `"a"+"bc"`). `format` is part of the
   key: a PNG request must not hit a cached PDF.
5. **Cache lookup.** `render_cache.content_hash` is the primary key, joined to
   `artifacts`. One indexed read, not a filesystem walk and not an S3 HEAD.
6. **Enqueue.** A `renders` row, then `pg_notify('catalog_jobs', '')` in the same
   transaction.
7. **Compile.** A subprocess with `--root` set to a per-render temp directory,
   `--ignore-system-fonts`, and a fixed environment.
8. **Store.** Content-addressed by the SHA256 of the bytes, `artifacts.sha256`
   unique with `ON CONFLICT DO UPDATE` so two concurrent identical renders share
   one row.
9. **Record.** One `usage_events` row per document, cache hits included.

## Job model

Every render is a row. A batch is a row plus N child rows. There is no second
execution path: "sync" means the request waits on the row.

Claim, one job per iteration:

```sql
with next as (
  select id from renders
   where status = 'queued' and attempts < 3
   order by created_at
   for update skip locked
   limit 1
)
update renders r
   set status = 'running',
       started_at = coalesce(r.started_at, now()),
       heartbeat_at = now(),
       attempts = r.attempts + 1
  from next
 where r.id = next.id
returning r.*;
```

Backed by a partial index `(status, created_at) where status in ('queued','running')`.

Wake-up is `LISTEN catalog_jobs` on a dedicated pooled connection, with a 1 second
fallback poll. A worker heartbeats every `min(15s, compile_timeout / 2)`.

Recovery runs on a timer and on boot, and is deliberately two statements:

```sql
-- attempts left: put it back
update renders set status = 'queued', heartbeat_at = null
 where status = 'running'
   and heartbeat_at < now() - interval '2 minutes'
   and attempts < 3;

-- attempts spent: fail it, do not strand it
update renders set status = 'failed', finished_at = now(),
       error = jsonb_build_object('type', '.../max-attempts-exceeded', ...)
 where status = 'running'
   and heartbeat_at < now() - interval '2 minutes'
   and attempts >= 3;
```

The second statement is the one that is easy to omit and expensive to omit: a
job that spends its last attempt stays `running` forever otherwise.

### Wait budget

The caller decides how long to hold the connection.

```
Prefer: wait=30          default, clamped to CATALOG_MAX_WAIT (120)
Prefer: wait=0
Prefer: respond-async
```

| Outcome | Status |
|---|---|
| terminal inside the budget | `200` with the artifact |
| still running at the deadline | `202` with `Location` and `Retry-After` |
| schema invalid | `422`, no job |
| over a limit | `413` |

A slow document is never a `504`. The wait polls the row with exponential backoff
from 10 ms to 200 ms, so a fast render is not delayed by a fixed sleep.

## Determinism

The claim is byte identity for the same template version, data, format, engine
version and font set. It is not claimed across engine versions.

Rules enforced today:

| Rule | Implementation |
|---|---|
| Compiler pinned | Typst 0.13.1 in the image, recorded per version as `engine_id` |
| Fonts pinned | bundled font sets, `--ignore-system-fonts`, system fonts deleted from the image |
| Clock fixed | `SOURCE_DATE_EPOCH=0`, `TZ=UTC` in the compile environment |
| Locale fixed | `LC_ALL=C.UTF-8`, `LANG=C.UTF-8` |
| Filesystem confined | `--root` plus a containment check on the entry path |
| Inputs ordered | canonical JSON before hashing and before writing `data.json` |
| No network at compile | compile never dials out; the hardened worker has no route off the host |

Verification today is a unit test that compiles the same input twice and compares
bytes, the integration suite, and a CI job that compiles the same input on two
runners and compares the hashes.

## Storage and artifacts

Two backends behind one interface (`Storage`): a local volume, and any
S3-compatible endpoint through the MinIO SDK. Methods are `put`, `get`, `exists`,
`delete`, `size`, `list(prefix)`, and `presigned_url(key, expires)`.

Layout in either backend:

```
artifacts/<sha256>        rendered bytes
blobs/<content-hash>/…    unpacked template source
source/<sha256>.zip       the upload exactly as published
data/<data-hash>          canonical render payload
```

Local writes go through a temp file and `os.replace`, so a reader never sees a
half-written artifact. Keys are resolved and checked for containment.

Downloads are signed, never guessed. The local backend verifies
`HMAC-SHA256(secret, "<sha256>:<exp>")` with a constant-time compare and a 10
minute TTL, then streams the bytes. S3 answers `302` to a presigned URL with a
300 second lifetime, so the API never carries the file.

## Data model

16 tables, 2 migrations, UUIDv7 primary keys generated in Python (RFC 9562, 48-bit
millisecond timestamp, 12-bit monotonic counter, 62 random bits), because Postgres
16 has no `uuidv7()` and `gen_random_uuid()` produces v4.

| Group | Tables |
|---|---|
| Tenancy | `accounts` |
| Credentials | `api_keys`, `users`, `sessions` |
| Registry | `fonts`, `font_sets`, `font_set_members`, `templates`, `template_versions`, `template_channels` |
| Rendering | `artifacts`, `batches`, `renders`, `render_cache` |
| Metering and audit | `usage_events`, `audit_events` |

Indexes that earn their place: partial `(status, created_at)` for the claim,
partial `(heartbeat_at)` for recovery, `gin(tags)` and `gin(title gin_trgm_ops)`
for search, and `render_cache`'s primary key on the content hash.

Migrations run under `pg_advisory_xact_lock`, so several starting replicas
serialise and exactly one applies each file. Applied versions are recorded in
`schema_migrations`.

## API

Base path `/v1`, JSON in and out, `application/problem+json` on failure
(RFC 9457). Timestamps are RFC 3339 in UTC. Errors carry a type URI, a title, a
status, and, for validation, an `errors[]` array of pointer, keyword, message.

Pagination is cursor based. Idempotency is a unique constraint on
`(account_id, idempotency_key)`; a concurrent retry returns the existing row
instead of creating a second one.

Route families:

| Family | Routes | Notes |
|---|---|---|
| Auth | 5 | setup, login, logout, state, me |
| Keys | 3 | list, create, revoke |
| Templates | 10 | list, detail, version, schema, files, publish, yank, patch, delete |
| Documents | 7 | create, batch, get, list, artifact, archive, batch get |
| Validation | 1 | no compile |
| Preview | 1 | candidate package to SVG |
| Meta and health | 3 | version, liveness, readiness |

MCP is one mounted endpoint outside these counts, at `POST /mcp`.

Public reads need no credential: templates, versions, schemas and editable files. Writes
need a scope: `render`, `templates:write`, `keys:write`, `templates:read`.

Health is split on purpose. `/healthz` touches nothing, so a brief database blip
does not restart a healthy container. `/readyz` probes Postgres with a 2 second
TCP timeout and reports why it is not ready.

## Authentication

Two principal types, one interface. Route code calls `principal.require(scope)`
and does not know which kind it got.

**Sessions.** Email and password, hashed with argon2id via argon2-cffi. The
session token is 32 random bytes, base64url encoded; only its SHA256 is stored.
Expiry is 30 days. The cookie is `HttpOnly`, `SameSite=Lax`, `Path=/`, and
`Secure` when the configured base URL is HTTPS. Logout deletes the row.

**API keys.** `cat_` plus 32 random bytes, shown once. Stored as
`SHA256(pepper || key)`, looked up by hash, listed by a 12 character prefix.
Scopes: `templates:read`, `templates:write`, `render`, `keys:write`. Revocation
sets `revoked_at`; the check runs on every request.

The first run creates the owner and closes signup (`count(users) > 0` returns
409). Password reset is a CLI operation and drops that user's sessions.

## MCP

`fastmcp 4.2.6`, Streamable HTTP at `POST /mcp`, stateless, JSON responses.
Sessions, SSE, protocol negotiation and `inputSchema` validation are the library's
job; the tools are thin wrappers over the same services the REST routes call.

Seven tools: `list_templates`, `get_template_schema`, `validate_document_data`,
`render_document`, `render_documents`, `get_render`, `get_batch`.

A bearer middleware runs before the protocol and rejects missing or revoked keys
with `401` and a JSON-RPC error body. A read tool then requires `templates:read`
and a render tool requires `render`. The job stores that key's account id and
key id. Because the inner route is `/`, the API rewrites a bare `/mcp` request
to `/mcp/` before routing, so clients do not have to follow a `307` on a POST.

## Dashboard

SvelteKit 3.4 with `adapter-static`, `ssr = false`, `prerender = false`. The
server ships `web/build` and answers any non-asset path with `index.html`, so the
dashboard is a client application behind the same origin and cookie as the API.

Type is Geist, a variable font on the weight axis (`wght` 100 to 900), with
Geist Mono on the same axis. Both are subset to Latin and Latin Extended and
shipped as four woff2 files under `static/fonts` (83,736 bytes, OFL 1.1). No
font or icon CDN is loaded at runtime. The favicon is `static/favicon.svg`.

The gallery shows each template's own sample. A card calls
`GET /v1/templates/:ns/:slug/versions/:v/files`, reads `sample.json`, then calls
`POST /v1/preview`. Loads start when the card enters the viewport (200px margin),
pass through a queue of three, and are cached per `namespace/slug@version` for
the session. A failed compile is cached as an empty sheet.

Page shapes come from the compiled SVG. The `viewBox` ratio drives a
`container-type: size` box sized by `min(100cqw, 100cqh * ratio)`, so a thermal
receipt, a letter and a landscape certificate each keep their own proportions
inside a fixed mat.

## Observability

OpenTelemetry, inert unless `CATALOG_OTEL_ENDPOINT` is set. One trace per
document, with these spans: `auth`, `resolve`, `validate`, `canonicalize_hash`,
`cache_lookup`, `queue_wait`, `compile`, `store`.

`queue_wait` is the reason the trace exists: it separates "the renderer is slow"
from "the box is saturated".

Metrics are Prometheus, and only carry low-cardinality labels: duration by format
and cache hit, counts by status, queue depth by status, compile seconds, compile
peak RSS, cache lookups by result, publish checks by name, HTTP by route template.

Nothing is labelled with template, version, account or render id. Those are
unbounded and would multiply time series per published template.

Logs are structured JSON with request id, render id, status, duration and counts.
No payloads, no document text.

## Limits

| Limit | Default | Variable |
|---|---|---|
| Pages per document | 50 | `CATALOG_MAX_PAGES` |
| Artifact bytes | 25 MiB | `CATALOG_MAX_ARTIFACT_BYTES` |
| Batch items | 100 | `CATALOG_MAX_BATCH_ITEMS` |
| Batch payload | 25 MiB | `CATALOG_MAX_BATCH_BYTES` |
| Sync wait | 30 s | `CATALOG_DEFAULT_WAIT` |
| Maximum wait | 120 s | `CATALOG_MAX_WAIT` |
| Compile wall clock | 30 s | `CATALOG_COMPILE_TIMEOUT` |
| Concurrent compiles | 2 | `CATALOG_WORKERS` |
| Artifact retention | 7 days | `CATALOG_RETENTION_DAYS` |

Configuration is validated in one pass at startup and every problem is reported
together, not one per restart.

## Latency

Compile time for `templates/invoice` at `1.0.1`, sample data, `SOURCE_DATE_EPOCH=0`,
`--ignore-system-fonts`. One warmup, then the timed runs. The binary is the host
`typst` 0.15.1 on an AMD Ryzen 5 4600H, 12 threads. The image pins Typst 0.13.1,
so these are not the release-image numbers. Every run in a format produced the
same byte length.

| Format | n | bytes | pages | min | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|---|---|
| pdf | 40 | 19,077 | 1 | 18 ms | 20 ms | 21 ms | 32 ms | 35 ms |
| svg | 20 | 71,767 | 1 | 15 ms | 16 ms | 18 ms | 20 ms | 20 ms |

Percentiles are linear between the nearest ranks. A cache hit does not compile.
It is one primary-key read on `render_cache.content_hash`. That read is not in
the table above.

No load test has been published. The budgets the service is built to stay
inside, still unchecked under concurrency, are cold p95 under 1.5 s, cached p95
under 250 ms, and a registry read p95 under 80 ms.

## Testing

88 unit and API tests run without a database. They cover canonicalization (key
order, integral floats, NaN rejection), the hash composition including the
`format` field and length framing, UUIDv7 monotonicity, semver ordering
(`2.10.0 > 2.9.0` and prerelease rules), channel resolution, settings validation,
storage key containment, S3 error translation, the HTTP contract with a test
client, and the MCP bearer check: a request with no key, or with a key the
server cannot resolve, is `401` with a JSON-RPC error before the protocol runs.

8 integration tests run against real Postgres, gated on `TEST_DATABASE_URL`.
Seven of them also need the Typst binary: publish, render, cache hit, cache
invalidation on a changed payload, all-or-nothing batch validation, batch
completion, and both branches of recovery (requeue with attempts left, fail when
spent). The eighth speaks MCP over the mounted endpoint: `tools/list` returns
the seven tools, and `tools/call` of `get_template_schema` on the published
invoice returns that version's schema and sample. A missing key and an
unknown key on that same endpoint are both `401`.

## Known gaps

Stated plainly, because each one is a claim this document does not make.

- One engine. The "bundle the previous engine" rule for upgrades is designed and
  not implemented, so a version pinned to a dropped engine would recompile rather
  than refuse.
- The in-process runner sets a wall-clock timeout and page and byte caps, but no
  `RLIMIT_AS` or CPU quota. Those limits come from the container in hardened mode.
- The retention reaper is specified and not implemented, so artifacts are never
  collected automatically.
- Session cookies rely on `SameSite=Lax`; there is no separate CSRF token.
- Batch archives are built into a temp file per request, not stored.
- Preview renders page one only.
