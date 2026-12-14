# AGENTS.md

Instructions for coding agents working in this repository. Read
[`CONTRIBUTING.md`](CONTRIBUTING.md) first: its non-negotiables win over anything
here. Architecture, measured numbers and known gaps live in
[`docs/TECHNICAL.md`](docs/TECHNICAL.md); decisions and their cost live in
[`docs/adr/`](docs/adr/).

Catalog is a self-hosted registry of versioned Typst templates. A version
publishes the JSON Schema its data must satisfy, the server validates against it,
and the pinned Typst binary compiles the package. Determinism is the product, not
a feature.

## Layout

| Path | What lives there |
|---|---|
| `server/src/catalog/adapters/engine` | Typst subprocess, diagnostics, pinned arguments |
| `server/src/catalog/adapters/storage` | local volume and S3 behind one interface |
| `server/src/catalog/domain/registry` | publish, versions, channels, schema |
| `server/src/catalog/domain/renders` | prepare, cache key, wait budget, batch |
| `server/src/catalog/domain/queue` | claim, heartbeat, crash recovery |
| `server/src/catalog/api/http/routes` | one router per family, no logic |
| `server/src/catalog/api/mcp` | fastmcp tools over the same services |
| `server/src/catalog/migrations` | numbered SQL, applied in filename order |
| `web/src/routes` | dashboard screens |
| `web/src/lib` | shell, editor, sheet, api client, session |
| `templates/invoice` | the only template that ships |

Imports layer upward: `core` imports nothing from the package, `adapters` and
`domain` sit above it, `api` may import everything. Keep it that way.

## Commands

Run these before calling a change done.

```bash
make check        # ruff, pyright, pytest (server only)
npm --prefix web run check     # svelte-check; the tree is at zero errors and zero warnings
npm --prefix web run build     # static output, catches route and import errors
```

Integration tests need a real database and a real compiler:

```bash
TEST_DATABASE_URL=postgresql://catalog:catalog@127.0.0.1:5432/catalog make test-integration
```

`uv` owns `server/`, `npm` owns `web/`. Do not run one from the other's tree.
`make check` does not touch the web.

## Invariants

- **A published version never changes.** Fix forward with a new version.
- **Determinism is a test.** Any change near the compile path keeps the two-runner
  hash job green: same version, data, format, engine and fonts produce one
  SHA256. Do not put timestamps, random ids, locale-dependent formatting or map
  iteration order into output.
- **The engine is pinned.** Typst 0.13.1 in `core/settings.py` and as the
  `Dockerfile` ARG, invoked as a subprocess with `--ignore-system-fonts`. Do not
  bump it to get a feature; every hash changes.
- **No AI and no network at render time.** No Office formats, no visual template
  editor, no fetch during a compile.
- **No new services.** Postgres is the queue, with `FOR UPDATE SKIP LOCKED` and
  `LISTEN/NOTIFY`. No Redis, broker, sidecar, Kubernetes, Helm or Terraform.
- **Every render is a job row.** The caller sets `Prefer: wait=N`; done is `200`,
  pending is `202`, never `504`.
- **Structured errors.** `application/problem+json` with pointers, never a
  formatted string.
- **The dashboard is not in the compile path.** It calls the API and never
  compiles anything itself.

## Changing the API

- Add the route in `api/http/routes`, register it in `api/http/app.py`, and put
  behaviour in `domain/`. Routes orchestrate, they do not compute.
- New table: the next number in `migrations/`, forward only, applied under an
  advisory lock by `db.py`.
- Update the route table in `docs/TECHNICAL.md` and `CHANGELOG.md` in the same
  change.
- Authorisation is `principal.require(scope)`. Do not hand-roll token checks.

## Changing the dashboard

- Tokens live in `web/src/app.css` under `@theme`. Use `text-ui*`,
  `rounded-control|card|sheet`, `bg-canvas|surface|raised|sunken`,
  `border-line|line-strong`, and the `ink|body|muted|subtle` text roles. Prefer a
  token to a hex or an arbitrary pixel value.
- Type is Allo Variable, vendored at `web/static/fonts` with its OFL licence,
  set to `ROND 30`. Do not add a font or icon CDN and do not swap the face.
- Icons are Lucide at 1.75 stroke. The favicon stays a linked asset, never
  vendored.
- A page's shape comes from the compiled SVG `viewBox`. Do not force an aspect
  ratio on a template sample.
- The gallery compiles each visible sample once per session through `loadSheet`.
  Keep that path lazy, queued and cached.
- Check 390px and 1440px. The render log and the key list become stacked rows
  below 640px; do not let a table scroll sideways.

## Writing

- No em dashes anywhere. A pre-commit hook greps for them.
- Comments explain only the non-obvious why. Do not narrate code.
- Commits are Conventional Commits. User-visible changes go under `Unreleased` in
  `CHANGELOG.md`; the release commit moves that section to a version.
- Documentation carries numbers and commands, not adjectives.

## Out of scope

A second account, billing, orgs, marketplaces, a hosted service, Kubernetes,
Helm and Terraform. Ask before adding a dependency that duplicates something
already in the tree.
