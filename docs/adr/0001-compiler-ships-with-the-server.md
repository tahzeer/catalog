# ADR-0001: The compiler ships in the server image

- Status: accepted
- Date: 2026-12-14

## Context

The product claim is byte-identical output for the same template version, data,
format, and font set. A compiler upgraded on its own schedule changes every
hash. A library binding also lets a compiler crash take down the API process.

## Decision

Typst 0.13.1 is pinned in the image and recorded on each published version as
`engine_id`. It is invoked as a subprocess with `--ignore-system-fonts`,
`SOURCE_DATE_EPOCH` from the request (0 for production renders), `TZ=UTC`, and
`LC_ALL=C.UTF-8`. Do not bump the pin to pick up a feature.

## Alternatives rejected

- A Typst library binding. A crash or a memory bug becomes an API outage.
- Resolving Typst from the host at runtime. Two machines then disagree.

## Consequences

One image carries the API and the compiler. An engine upgrade is a product
release, because every stored hash changes. The previous engine is not bundled,
so a version pinned to a dropped engine recompiles on the new binary.
