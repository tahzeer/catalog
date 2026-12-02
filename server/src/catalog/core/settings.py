"""Configuration. One source of truth, validated in one pass at startup."""

from __future__ import annotations

import ipaddress
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

Binding = Literal["required", "disabled"]
LogFormat = Literal["json", "text"]
Storage = Literal["local", "s3"]
Queue = Literal["postgres"]


def is_loopback(host: str) -> bool:
    if host in {"localhost"}:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class Settings(BaseSettings):
    """Environment-driven settings. Every field maps to one variable.

    Names are prefixed with ``CATALOG_`` except ``DATABASE_URL`` and
    ``FORWARDED_ALLOW_IPS``, which follow the conventions of their tools.
    """

    model_config = SettingsConfigDict(
        env_prefix="CATALOG_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    # identity
    version: str = "0.1.0"
    image_digest: str = "unknown"

    # database
    database_url: str = Field(default="", validation_alias="DATABASE_URL")

    # network
    listen: str = "127.0.0.1"
    port: int = 8080
    base_url: str | None = None
    forwarded_allow_ips: str = Field(default="127.0.0.1", validation_alias="FORWARDED_ALLOW_IPS")

    # storage and queue
    data_dir: Path = Path("/var/lib/catalog")
    package_dir: Path = Path("/app/packages")
    storage: Storage = "local"
    s3_endpoint: str = ""
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_bucket: str = "catalog"
    s3_secure: bool = True
    s3_region: str = ""
    queue: Queue = "postgres"

    # engine
    engine: str = "typst-0.13.1"
    workers: int = 2
    compile_timeout: int = 30

    # auth
    auth: Binding = "required"
    signing_secret: str | None = None
    key_pepper: str | None = None

    # http
    default_wait: int = 30
    max_wait: int = 120

    # limits
    max_pages: int = 50
    max_artifact_bytes: int = 26_214_400
    max_batch_items: int = 100
    max_batch_bytes: int = 26_214_400
    retention_days: int = 7

    # telemetry
    log_format: LogFormat = "json"
    otel_endpoint: str | None = None
    otel_sample: float = 1.0

    def validate_settings(self) -> list[str]:
        """Return every problem at once. Empty means usable."""
        problems: list[str] = []

        if not self.database_url:
            problems.append("DATABASE_URL is required")

        if self.storage == "s3":
            for name in ("s3_endpoint", "s3_access_key", "s3_secret_key", "s3_bucket"):
                if not getattr(self, name):
                    problems.append(f"CATALOG_{name.upper()} is required when storage is s3")

        if self.auth == "disabled" and not is_loopback(self.listen):
            problems.append(
                "CATALOG_AUTH=disabled is only allowed when CATALOG_LISTEN is a loopback "
                f"address, got {self.listen!r}"
            )

        if self.base_url is not None:
            if not self.base_url.startswith(("http://", "https://")):
                problems.append("CATALOG_BASE_URL must start with http:// or https://")
            elif self.base_url.endswith("/"):
                problems.append("CATALOG_BASE_URL must not end with a slash")

        if self.default_wait <= 0:
            problems.append("CATALOG_DEFAULT_WAIT must be greater than 0")
        if self.max_wait < self.default_wait:
            problems.append("CATALOG_MAX_WAIT must be >= CATALOG_DEFAULT_WAIT")

        for name in (
            "port",
            "workers",
            "compile_timeout",
            "max_pages",
            "max_artifact_bytes",
            "max_batch_items",
            "max_batch_bytes",
        ):
            if getattr(self, name) <= 0:
                problems.append(f"CATALOG_{name.upper()} must be greater than 0")

        if self.retention_days < 0:
            problems.append("CATALOG_RETENTION_DAYS must be >= 0")

        if not 0.0 <= self.otel_sample <= 1.0:
            problems.append("CATALOG_OTEL_SAMPLE must be between 0 and 1")

        return problems

    @property
    def package_path(self) -> Path | None:
        """Vendored Typst packages, or None when the image carries none."""
        return self.package_dir if self.package_dir.is_dir() else None

    @property
    def effective_base_url(self) -> str | None:
        return self.base_url


def load_settings() -> Settings:
    return Settings()
