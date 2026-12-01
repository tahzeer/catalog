# syntax=docker/dockerfile:1

# ---------- build ----------
FROM python:3.12-slim-bookworm AS build

COPY --from=ghcr.io/astral-sh/uv:0.5.11 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

COPY server/pyproject.toml server/uv.lock* server/README.md ./
COPY server/src ./src

RUN uv sync --frozen --no-dev --no-editable 2>/dev/null \
 || uv sync --no-dev --no-editable

# ---------- runtime ----------
FROM debian:bookworm-slim

ARG TARGETARCH
ARG TYPST_VERSION=0.13.1

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl libfontconfig1 postgresql-client-16 \
 && rm -rf /var/lib/apt/lists/*

# Typst, pinned by version.
# TODO(phase-1): pin the download by sha256 before v0.1.0. The determinism
# claim depends on an exact binary, so an unpinned install must not ship.
RUN set -eux; \
    case "${TARGETARCH}" in \
      amd64) typst_arch=x86_64 ;; \
      arm64) typst_arch=aarch64 ;; \
      *) echo "unsupported arch: ${TARGETARCH}" >&2; exit 1 ;; \
    esac; \
    curl -fsSL -o /tmp/typst.tar.xz \
      "https://github.com/typst/typst/releases/download/v${TYPST_VERSION}/typst-${typst_arch}-unknown-linux-musl.tar.xz"; \
    tar -xJf /tmp/typst.tar.xz -C /usr/local/bin --strip-components=1; \
    rm /tmp/typst.tar.xz; \
    typst --version

# No system fonts. Every font is bundled in a font set and pinned by hash.
# Removing them eliminates the silent fallback path.
RUN rm -rf /usr/share/fonts /usr/local/share/fonts /etc/fonts/fonts.conf

RUN useradd --create-home --uid 10001 catalog \
 && mkdir -p /var/lib/catalog \
 && chown -R catalog:catalog /var/lib/catalog

COPY --from=build /app/.venv /app/.venv
COPY --from=build /app/src /app/src

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    CATALOG_DATA_DIR=/var/lib/catalog \
    SOURCE_DATE_EPOCH=0 \
    LC_ALL=C.UTF-8 \
    TZ=UTC

WORKDIR /app
USER catalog

EXPOSE 8080

HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=3).status == 200 else 1)"

ENTRYPOINT ["catalog"]
CMD ["serve"]
