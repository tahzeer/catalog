# ADR-0003: Every render is a job row

- Status: accepted
- Date: 2026-12-14

## Context

Callers want a finished PDF on the same request, and they also send batches
that will not finish inside an HTTP timeout. A second code path for "sync"
would be the one that skips the cache, the retry, or the crash recovery.

## Decision

There is one execution path. `prepare` inserts a `renders` row. The caller sets
`Prefer: wait=N` (default 30 seconds, clamped to 120). A terminal row inside
the budget is `200`. A row still running at the deadline is `202` with
`Location` and `Retry-After`. Schema failure is `422` and inserts nothing. The
wait polls the row from 10 ms, backing off to 200 ms. A slow document is never
a `504`.

## Alternatives rejected

- Compile inside the request and only persist failures. A dropped connection
  then has no id to resume.
- Hold the request until the compile finishes and return `504` at the proxy
  timeout. The client cannot tell a slow document from a dead server.

## Consequences

Cached and cold renders share the hash lookup. A batch is one parent row plus
N child rows, not a different pipeline. The API owes a status route for every
id it returns.
