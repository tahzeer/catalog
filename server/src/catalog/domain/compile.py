"""One compile sandbox.

Publish, preview and the queue runner all unpack a package into a scratch
directory, compile it, and remove the directory. Keeping that in one place means
the three callers cannot drift on cleanup or on how files reach the engine.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from catalog.adapters.engine.base import CompileInput, CompileOutput, Engine, Format, Limits
from catalog.core.errors import CatalogError


async def compile_files(
    engine: Engine,
    files: dict[str, bytes],
    *,
    entry: str,
    data_json: bytes,
    format: Format,
    package_path: Path | None,
    limits: Limits | None = None,
    epoch: int | None = None,
    prefix: str,
) -> CompileOutput:
    """Compile a package in a temp directory and always remove it.

    CompileError is not caught: each caller maps it to the error shape its own
    API exposes.
    """
    workdir = Path(tempfile.mkdtemp(prefix=prefix))
    root = workdir.resolve()
    try:
        for relative, blob in files.items():
            target = (workdir / relative).resolve()
            if root not in target.parents:
                raise CatalogError("bad-request", f"path escapes the package: {relative}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(blob)

        return await engine.compile(
            CompileInput(
                root=workdir,
                entry=entry,
                data_json=data_json,
                format=format,
                epoch=0 if epoch is None else epoch,
                package_path=package_path,
                limits=limits or Limits(),
            )
        )
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


__all__ = ["compile_files"]
