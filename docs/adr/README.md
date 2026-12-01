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
| 0001 | Typst as the first engine | to write |
| 0002 | Immutable template versions and enforced semver | to write |
| 0003 | Content-addressed cache and artifacts | to write |
| 0004 | Apache-2.0 for the core | to write |
| 0005 | One job model with a caller-chosen wait budget | to write |
| 0006 | Determinism scope: engine version and font set, not image digest | to write |
| 0007 | `renders` owns the noun, batch is a modifier | to write |

## Rules

- An accepted ADR is not edited to change its decision. Write a new one and
  mark the old one superseded.
- If code and an ADR disagree, the ADR is wrong and gets fixed first.
- A decision that only lives in a chat thread is not a decision.
