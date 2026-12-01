# Changelog

All notable changes to this project are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
This project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Separately from the project version, every published template version carries its
own semver, enforced at publish time.

## Unreleased

### Added

- Repository scaffold: package layout, tooling, container and compose files.
- Architecture decision record format and index in `docs/adr/`.
- `catalog` CLI: `--version`, `serve`, `config check`, `healthcheck`, `doctor`.
  Remaining commands are registered and fail with a clear message.
- FastAPI app factory with `GET /healthz`, `GET /readyz`, and `GET /v1/meta`.
- Configuration layer that reports every problem at once instead of failing on
  the first one.
- RFC 9457 problem details with a fixed status per error type.
- RFC 9562 UUIDv7 generator and prefixed ids.
- JSON canonicalization and the cache key, with `format` in the hash and every
  field length-prefixed.
- Structured logging, JSON by default.
- HMAC signing and verification for artifact URLs.

### Notes

Nothing is implemented yet. The engine, registry, queue, and API are stubs.

[Unreleased]: https://github.com/tahzeer/catalog/commits/main
