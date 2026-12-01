# Contributing

## Set up

Requirements: Python 3.12, [uv](https://docs.astral.sh/uv/), Docker, Node 22.

```bash
git clone https://github.com/tahzeer/catalog
cd catalog
cp .env.example .env
docker compose -f docker-compose.dev.yml up -d
make install
cd server && uv run catalog config check && cd ..
```

`uv` owns `server/`. `npm` owns `web/`. Neither reaches into the other.

Daily loop:

```bash
make test        # pytest, in server/
make lint        # ruff
make type        # pyright
make fmt
```

Or from inside `server/`:

```bash
uv run catalog --version
uv run pytest
```

Web:

```bash
make web-install
make web-dev
```

`npm run dev` proxies `/v1` to `http://localhost:8080`, so run the API with
`cd server && uv run catalog serve --reload` in another terminal.

## Rules that are not negotiable

1. **The contract is the product.** A template version that has been published
   never changes. Fix forward with a new version.
2. **Determinism is a test, not a claim.** Any change that touches the compile
   path must keep the two-runner hash test green. If you cannot keep it green,
   say so in the pull request instead of weakening the test.
3. **No network at render time.** A compile that needs to fetch anything is a
   bug.
4. **No new services.** No Redis, no broker, no object store, no sidecar in the
   default deployment. Compose runs two containers and that is the point.
5. **Structured errors.** Failures return machine-readable diagnostics, never a
   formatted string.

## Pull requests

- One concern per pull request.
- Tests for behaviour, not for coverage.
- Update `CHANGELOG.md` under `Unreleased` when the change is user visible.
- If you change an endpoint, update the API section of the design notes in the same pull request.
- Keep commits in Conventional Commits form. The changelog is generated from
  them.

## Scope

Accounts, billing, orgs, marketplaces, Kubernetes, Helm, and Terraform are out
of scope here.

If you are unsure whether something belongs, open an issue before writing code.

## Licence

Contributions are accepted under Apache-2.0. By opening a pull request you
agree to licence your contribution under those terms.
