# syntax=docker/dockerfile:1

# ---------- web ----------
FROM node:22-alpine AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

# ---------- python ----------
FROM python:3.12-slim-bookworm AS build

COPY --from=ghcr.io/astral-sh/uv:0.12.3 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

COPY server/pyproject.toml server/uv.lock* server/README.md ./
COPY server/src ./src

RUN uv sync --frozen --no-dev --no-editable 2>/dev/null \
 || uv sync --no-dev --no-editable

# ---------- runtime ----------
# Same base as the build stage: the venv symlinks to its interpreter.
FROM python:3.12-slim-bookworm

ARG TARGETARCH
ARG TYPST_VERSION=0.13.1

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl xz-utils libfontconfig1 \
 && rm -rf /var/lib/apt/lists/*

# Typst, pinned by version.
# TODO(phase-1): pin the download by sha256. The determinism claim depends on an
# exact binary, so an unpinned install must not ship.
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

# No system fonts. Every font is bundled and pinned by hash.
RUN rm -rf /usr/share/fonts /usr/local/share/fonts /etc/fonts/fonts.conf

RUN useradd --create-home --uid 10001 catalog \
 && mkdir -p /var/lib/catalog \
 && chown -R catalog:catalog /var/lib/catalog

COPY --from=build /app/.venv /app/.venv
COPY --from=build /app/src /app/src
COPY --from=web /web/build /app/web
COPY templates /app/templates
COPY packages /app/packages

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    CATALOG_DATA_DIR=/var/lib/catalog \
    CATALOG_WEB_DIR=/app/web \
    CATALOG_PACKAGE_DIR=/app/packages \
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
