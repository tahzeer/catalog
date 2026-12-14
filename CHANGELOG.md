# Changelog

All notable changes to this project are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
This project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Separately from the project version, every published template version carries its
own semver, enforced at publish time.

## [Unreleased]

## [0.1.2] - 2026-12-14

MCP acts as the key that called it. Document hashes from 0.1.1 still apply:
the compiler pin and the cache key are unchanged.

### Added

- Agent instructions for the repository, in `AGENTS.md`.
- An MCP smoke test: `tools/list`, one tool call against the invoice, and `401`
  for a missing or unknown key.

### Changed

- Design decisions that are expensive to reverse are recorded in `docs/adr`.
  The technical reference keeps limits, the hash layout, and measured compile
  times instead of source line counts.
- MCP tools run as the authenticated key: reads require `templates:read`, renders
  require `render`, and usage records the key's account and key id instead of the
  single instance account. A key created with the default scopes already has both.
- Dashboard type is Geist and Geist Mono, vendored as Latin and Latin Extended
  variable fonts (83,736 bytes). The favicon is a local file instead of a CDN
  link.
- Publish, yank, patch, and delete live in the registry. Preview, publish, and
  the runner share one compile sandbox.

### Fixed

- The MCP connection guide's template example is `local/invoice`, the template
  this repository ships.

## [0.1.1] - 2026-12-02

A dashboard release. The registry and the render pipeline are unchanged, so
templates and document hashes from 0.1.0 carry over.

### Changed

- Dashboard rebuilt around the rendered page. The gallery shows each template's
  compiled sample as a sheet, the detail page pins a sheet beside the contract,
  and versions are picked from the version table instead of a select.
- Dashboard type is Allo, shipped as one subset variable font under the OFL, with
  the system monospace stack. No font or icon CDN is loaded at runtime.
- Renders and API keys become stacked rows below 640px rather than squeezed
  tables. The mobile shell gains the section navigation it was missing.
- The README carries screenshots of the gallery, the editor and a template
  version, under `docs/screens`.

### Fixed

- The release notes told people to pull an image tag with a `v` prefix, but the
  published tag has none. The pull command is now derived from the ref.
- The template detail page linked `Edit` and `New version` to the same URL.
- Renders rows changed height when a timestamp wrapped.
- The Vite dev proxy was gone, so `npm run dev` could not reach `/v1`. It is
  restored, matching `web/README.md`.

## [0.1.0] - 2026-12-02

First tagged release. Self-hosted only; nothing is hosted.

### Added

- Engine adapter for Typst 0.13.1, run as a subprocess with a pinned binary and
  a confined root.
- Structured compiler diagnostics (file, line, column, severity, message) rather
  than a text blob.
- JSON canonicalization and content hashing, with `format` in the cache key and
  every field length-framed.
- Registry: publish pipeline with schema, sample and compile checks; immutable
  versions; semver diff; channels; yank without delete.
- Job model on Postgres: claim with `FOR UPDATE SKIP LOCKED`, `LISTEN/NOTIFY`
  wake-up, heartbeats, and two-statement crash recovery.
- Document endpoints for one and many, with a caller-chosen wait budget that
  returns `202` instead of timing out.
- Server-side preview that compiles with the same pinned binary and returns SVG.
- Local accounts: owner setup on first run, argon2id passwords, hashed session
  tokens, and API keys with scopes, revocable from the dashboard.
- MCP server on fastmcp with seven tools over Streamable HTTP.
- Storage adapters for a local volume and any S3-compatible endpoint through the
  MinIO SDK, with HMAC-signed URLs or presigned redirects.
- CLI: `serve`, `worker`, `migrate`, `publish`, `render`, `admin bootstrap`,
  `admin reset-password`, `config check`, `healthcheck`, `doctor`.
- Dashboard: sign in, first-run setup, gallery, template detail with a schema
  tree, editor with live preview and publish, render log, API keys, and a served
  MCP connection guide at `/mcp.txt`.
- CI workflows for the server, integration tests against Postgres and the real
  compiler, the dashboard, and the image; a two-runner determinism check; and a
  tagged release that publishes a multi-arch image.

### Notes

- Known gaps are listed in `docs/TECHNICAL.md`: the engine version matrix, the
  retention reaper, in-process resource limits, and a CSRF token are designed and
  not built.

[Unreleased]: https://github.com/tahzeer/catalog/compare/v0.1.2...HEAD
[0.1.2]: https://github.com/tahzeer/catalog/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/tahzeer/catalog/releases/tag/v0.1.1
[0.1.0]: https://github.com/tahzeer/catalog/releases/tag/v0.1.0
