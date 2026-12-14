# ADR-0004: The cache key is a length-framed content hash

- Status: accepted
- Date: 2026-12-14

## Context

Two payloads that differ only in key order must hit the same document. Two
payloads that differ in format must not. Concatenating raw fields lets
`"ab" + "c"` collide with `"a" + "bc"`.

## Decision

The cache key is SHA-256 over length-framed fields, each prefixed with a 4-byte
big-endian length:

```
catalog/v1
version content hash
sha256(canonical JSON data)
format
engine id
sha256(canonical options)
```

Canonical JSON sorts object keys, drops insignificant whitespace, collapses
integral floats, and rejects non-finite numbers. `format` is one of the fields.

## Alternatives rejected

- Hash the raw request body. Key order and whitespace become cache misses, and
  a PNG can collide with a PDF.
- A semantic diff of the template. The byte identity claim needs the exact
  inputs, not a judgement about whether the template "changed".

## Consequences

`render_cache.content_hash` is the primary key. A format or engine change is a
miss, which is the point. Readers do not walk the filesystem or issue an S3
HEAD to answer a cache lookup.
