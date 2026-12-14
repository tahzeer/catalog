# ADR-0006: A session and an API key are one principal

- Status: accepted
- Date: 2026-12-14

## Context

The dashboard signs in with a cookie. Agents send `Authorization: Bearer`.
Route code that branches on which one arrived will eventually check only one
of them.

## Decision

Both resolve to a `Principal` with an account id, an optional key id, and a
set of scopes. Routes call `principal.require(scope)` and do not inspect the
credential. Passwords are argon2id (`time_cost=3`, `memory_cost=65536` KiB,
`parallelism=4`, 16 byte salt, 32 byte hash). The session token is 32 random
bytes. Only its SHA-256 is stored. Expiry is 30 days. An API key is `cat_`
plus 32 random bytes, stored as `SHA-256(pepper || key)`, and listed by a 12
character prefix. The first user closes signup.

MCP uses the same key. A read tool requires `templates:read`. A render tool
requires `render`. The job stores that key's account id and key id.

## Alternatives rejected

- Separate middleware stacks for the cookie and the bearer token. Scope checks
  then diverge.
- Anonymous MCP. The render path would have no account to bill or revoke.

## Consequences

Revocation is one column, `revoked_at`, checked on every request. There is no
CSRF token. The cookie is `HttpOnly`, `SameSite=Lax`, and `Secure` only when
the base URL is HTTPS.
