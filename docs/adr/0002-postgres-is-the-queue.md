# ADR-0002: Postgres is the queue

- Status: accepted
- Date: 2026-12-14

## Context

A render can outlive the HTTP request, and a crashed worker must not leave a
job running forever. A second broker would be another service to run, back up,
and keep in sync with the job row that already has to live in Postgres.

## Decision

The `renders` table is the queue. Claim is one row per iteration:

`SELECT … FOR UPDATE SKIP LOCKED`, then `UPDATE` to `running` and increment
`attempts`. Wake-up is `LISTEN catalog_jobs` on a dedicated pool connection,
with a 1 second poll if the notify is missed. Recovery is two statements: requeue
while `attempts < 3` and the heartbeat is older than 2 minutes, otherwise mark
`failed`.

## Alternatives rejected

- Redis, or any other broker. The job row would still be in Postgres, so the
  broker would be a second source of truth.
- An in-memory queue. A process restart loses the work the caller was given an
  id for.

## Consequences

The pool is 1 to 10 connections, and one of them is held for `LISTEN`. There is
no broker to operate. Queue depth is a SQL count, not a metric scraped from
another process.
