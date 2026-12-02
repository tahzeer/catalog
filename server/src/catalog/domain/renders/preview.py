"""Preview a candidate package.

Compiles in the same sandbox as a real render and returns SVG for page one.
Running Typst in the browser would be faster but would drift from the pinned
engine, and a preview that lies about the output is worse than a slow one.
"""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path
from typing import Any

from catalog.adapters.engine.base import CompileError, CompileInput, Limits
from catalog.adapters.engine.typst import TypstEngine
from catalog.adapters.storage.base import Storage
from catalog.core.canonical import canonical_bytes
from catalog.core.errors import CatalogError, FieldError
from catalog.core.settings import Settings
from catalog.domain.registry import repository

REQUIRED = ("catalog.json", "schema.json", "sample.json")


async def preview_svg(
    db: Any,
    storage: Storage,
    settings: Settings,
    *,
    template: str,
    version: str | None,
    data: dict[str, Any],
    files: dict[str, bytes] | None = None,
) -> dict[str, Any]:
    package: dict[str, bytes]
    if files and all(name in files for name in REQUIRED):
        package = dict(files)
    else:
        namespace, slug = template.split("/", 1)
        exact = version if version and version[:1].isdigit() else None
        record = await repository.resolve(
            db,
            namespace=namespace,
            slug=slug,
            version=exact,
            channel=None if exact else (version or "stable"),
        )
        package = await repository.load_files(storage, record)
        if files:
            package.update(files)

    manifest = json.loads(package["catalog.json"]) if "catalog.json" in package else {}
    schema = json.loads(package["schema.json"]) if "schema.json" in package else {}
    entry = str(manifest.get("entry", "main.typ"))

    errors = repository.validation_errors(schema, data)
    if errors:
        count = len(errors)
        raise CatalogError(
            "schema-invalid",
            f"{count} field{'s are' if count != 1 else ' is'} invalid",
            errors=errors,
        )

    workdir = Path(tempfile.mkdtemp(prefix="catalog-preview-"))
    try:
        for relative, blob in package.items():
            target = workdir / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(blob)

        engine = TypstEngine(version=settings.engine)
        try:
            output = await engine.compile(
                CompileInput(
                    root=workdir,
                    entry=entry,
                    data_json=canonical_bytes(data),
                    format="svg",
                    package_path=settings.package_path,
                    limits=Limits(
                        max_pages=settings.max_pages,
                        max_bytes=settings.max_artifact_bytes,
                        wall_clock=float(settings.compile_timeout),
                    ),
                )
            )
        except CompileError as exc:
            raise CatalogError(
                "compile-failed",
                "template does not compile",
                errors=[
                    FieldError(
                        pointer=item.file or entry,
                        keyword="compile",
                        message=f"line {item.line or '?'}: {item.message}",
                    )
                    for item in exc.diagnostics
                ],
            ) from exc
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

    return {
        "svg": output.data.decode("utf-8", "replace"),
        "page_count": output.page_count,
        "duration_ms": output.duration_ms,
    }
