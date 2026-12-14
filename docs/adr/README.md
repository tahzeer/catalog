# Architecture decision records

One record per decision that is expensive to reverse. A record is short: the
decision, why it won, what it costs, and what was rejected.

## Format

File name: `NNNN-short-slug.md`, numbered in order, never reused.

```markdown
# ADR-0007: Title

- Status: proposed | accepted | superseded by ADR-NNNN
- Date: YYYY-MM-DD

## Context

What forces are in play. Two or three paragraphs at most.

## Decision

The thing we are doing, stated as a rule someone can follow.

## Alternatives rejected

- Option. Why not.

## Consequences

What becomes easy. What becomes hard. What we now owe.
```

## Index

| ADR | Title | Status |
|---|---|---|
| [0001](0001-compiler-ships-with-the-server.md) | The compiler ships in the server image | accepted |
| [0002](0002-postgres-is-the-queue.md) | Postgres is the queue | accepted |
| [0003](0003-render-is-a-job.md) | Every render is a job row | accepted |
| [0004](0004-length-framed-content-hash.md) | The cache key is a length-framed content hash | accepted |
| [0005](0005-schema-before-a-job.md) | The schema is checked before a job exists | accepted |
| [0006](0006-one-principal.md) | A session and an API key are one principal | accepted |
| [0007](0007-dashboard-does-not-compile.md) | The dashboard does not compile | accepted |


## Rules

- An accepted ADR is not edited to change its decision. Write a new one and
  mark the old one superseded.
- If code and an ADR disagree, the ADR is wrong and gets fixed first.
- A decision that only lives in a chat thread is not a decision.
