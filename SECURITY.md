# Security

## Reporting

Do not open a public issue for a vulnerability.

Email the maintainer at the address on the GitHub profile
(https://github.com/tahzeer), or use GitHub private vulnerability reporting on
this repository. Include a reproduction and the affected version.

Expect an acknowledgement within 72 hours. There is no bug bounty.

## Supported versions

Only the latest minor release receives fixes. This is a v0.x project.

## Threat model

Catalog compiles templates you or others publish. A template is code in a
limited language, so the interesting question is what a hostile template can do.

| Threat | Control |
|---|---|
| Template reads host files | Compile runs with `--root` set to the unpacked version directory, in a container, as a non-root user |
| Template reaches the network | The whole stack runs on a Docker `internal` network with no egress |
| Fork bomb, CPU bomb | Process limits, CPU quota, wall clock timeout |
| Huge output | Page cap and byte cap, fail closed |
| Zip bomb on publish | Streaming extraction with uncompressed, entry count, and ratio caps |
| Path traversal in a package | Absolute, `..`, and backslash names rejected, containment re-checked after resolution |
| Symlink escape | Symlinks and special files rejected at extraction |
| Stolen API key | Hashed at rest, prefix lookup, scopes, revoke, optional expiry |
| Artifact enumeration | HMAC signed URLs, unguessable sha256, short TTL |
| XSS through the dashboard | Template text is never rendered as HTML, strict CSP |
| XSS through published assets | Assets are served only inside a zip, never inline from the app origin |

## Isolation profiles

**Trusted mode** is the default and runs compile inside the API process as a
subprocess with `--root`, resource limits, and no network. It is appropriate
when every template author is you.

**Hardened mode** runs `catalog worker` as a separate container on the internal
network. Use it when you accept templates you did not write, and always when a
model generated them.

Neither mode is a kernel-level sandbox. Do not describe either as one.

## Out of scope

- Denial of service from an authenticated tenant with legitimate quota.
- Vulnerabilities in Typst itself. Report those upstream.
- Anything requiring host root, which the project never asks for.

## Secrets

The API key pepper and the artifact URL signing key are generated at first boot,
stored in the database, and captured by `catalog backup`. Environment variables
override them for rotation or multi-node deployments. Never commit either.
