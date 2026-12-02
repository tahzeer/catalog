# Changelog

All notable changes to this project are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
This project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Separately from the project version, every published template version carries its
own semver, enforced at publish time.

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

[Unreleased]: https://github.com/tahzeer/catalog/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/tahzeer/catalog/releases/tag/v0.1.0
