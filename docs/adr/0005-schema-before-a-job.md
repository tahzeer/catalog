# ADR-0005: The schema is checked before a job exists

- Status: accepted
- Date: 2026-12-14

## Context

A published template version promises a JSON Schema. Compiling data that fails
that schema spends a worker slot and returns a Typst diagnostic instead of the
field path the caller can fix. Semver channel order is also not lexicographic,
so `2.10.0` and `2.9.0` cannot be ordered in SQL with a text sort.

## Decision

`prepare` resolves the version or channel, validates with JSON Schema 2020-12,
and only then inserts a job. Validation errors carry a JSON Pointer, a keyword,
and a message. No compile starts. Channels (`stable`, `latest`, `beta`) are
resolved in Python from the published versions and stored on
`template_channels`. A published version is immutable. A fix is a new version.
Yank removes it from the channels. It does not delete the row.

## Alternatives rejected

- Let Typst be the validator. The error is a source location, not a field path,
  and the job row already exists.
- Store channel heads with `ORDER BY version DESC`. That order is wrong for
  semver.

## Consequences

Invalid data is cheap. The channel a render used is the one recorded on the
row, so a later publish does not change a document that was already queued.
