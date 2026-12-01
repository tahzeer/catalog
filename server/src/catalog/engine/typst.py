"""Typst adapter.

Typst runs as a subprocess, never as a library. That keeps the pinned binary
exactly the pinned binary, gives real timeout and kill semantics, and means a
crash in the compiler cannot take the API down with it.
"""

from __future__ import annotations

import asyncio
import os
import shutil
import tempfile
import time
from pathlib import Path

from catalog.engine import diagnostics as diag
from catalog.engine.base import (
    CONTENT_TYPES,
    Capabilities,
    CompileError,
    CompileInput,
    CompileOutput,
    EngineLimitError,
    Format,
)

_EXTENSIONS: dict[str, str] = {"pdf": "pdf", "svg": "svg", "png": "png"}


class TypstEngine:
    def __init__(
        self,
        binary: str = "typst",
        version: str = "0.13.1",
        image_digest: str | None = None,
        ignore_system_fonts: bool = True,
    ) -> None:
        self._binary = binary
        self._version = version
        self._image_digest = image_digest
        self._ignore_system_fonts = ignore_system_fonts

    def id(self) -> str:
        base = f"typst-{self._version}"
        return f"{base}@{self._image_digest}" if self._image_digest else base

    def capabilities(self) -> Capabilities:
        return Capabilities(formats=frozenset(CONTENT_TYPES))

    async def compile(self, inp: CompileInput) -> CompileOutput:
        if inp.format not in CONTENT_TYPES:
            raise CompileError(f"unsupported format: {inp.format}")

        root = inp.root.resolve()
        entry = (root / inp.entry).resolve()
        if root not in entry.parents and entry != root:
            raise CompileError(f"entry file escapes the template root: {inp.entry}")
        if not entry.is_file():
            raise CompileError(f"entry file not found: {inp.entry}")

        (root / "data.json").write_bytes(inp.data_json)

        workdir = Path(tempfile.mkdtemp(prefix="catalog-typst-", dir=root.parent))
        try:
            output, pattern = self._output_path(workdir, inp.format)

            argv = [
                self._binary,
                "compile",
                "--root",
                str(root),
                "--format",
                inp.format,
            ]
            for font_dir in inp.font_paths:
                argv += ["--font-path", str(font_dir)]
            if inp.package_path is not None:
                argv += ["--package-path", str(inp.package_path)]
            if self._ignore_system_fonts:
                argv.append("--ignore-system-fonts")
            argv += [inp.entry, str(pattern)]

            env = {
                "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
                "HOME": str(workdir),
                "TMPDIR": str(workdir),
                "SOURCE_DATE_EPOCH": str(inp.epoch),
                "TZ": "UTC",
                "LC_ALL": "C.UTF-8",
                "LANG": "C.UTF-8",
            }

            started = time.perf_counter()
            code, stderr = await self._run(argv, env, inp)
            duration_ms = int((time.perf_counter() - started) * 1000)

            if code != 0:
                parsed = diag.parse(stderr)
                raise CompileError(diag.summary(parsed), parsed)

            data, page_count = self._collect(workdir, inp.format, output)

            if page_count > inp.limits.max_pages:
                raise EngineLimitError(
                    f"document has {page_count} pages, limit is {inp.limits.max_pages}"
                )
            if len(data) > inp.limits.max_bytes:
                raise EngineLimitError(
                    f"artifact is {len(data)} bytes, limit is {inp.limits.max_bytes}"
                )

            return CompileOutput(
                data=data,
                format=inp.format,
                page_count=page_count,
                duration_ms=duration_ms,
                content_type=CONTENT_TYPES[inp.format],
                diagnostics=diag.parse(stderr),
            )
        finally:
            shutil.rmtree(workdir, ignore_errors=True)

    def _output_path(self, workdir: Path, fmt: Format) -> tuple[Path, Path]:
        ext = _EXTENSIONS[fmt]
        if fmt == "pdf":
            single = workdir / f"out.{ext}"
            return single, single
        # Multi-page formats write one file per page; page 1 is the preview.
        return workdir / f"out-1.{ext}", workdir / f"out-{{p}}.{ext}"

    async def _run(
        self, argv: list[str], env: dict[str, str], inp: CompileInput
    ) -> tuple[int, str]:
        process = await asyncio.create_subprocess_exec(
            *argv,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
            cwd=str(inp.root),
        )
        try:
            _, stderr = await asyncio.wait_for(process.communicate(), timeout=inp.limits.wall_clock)
        except TimeoutError:
            process.kill()
            await process.wait()
            raise EngineLimitError(f"compile exceeded {inp.limits.wall_clock:g}s") from None
        return process.returncode or 0, stderr.decode("utf-8", "replace")

    def _collect(self, workdir: Path, fmt: Format, single: Path) -> tuple[bytes, int]:
        if fmt == "pdf":
            if not single.is_file():
                raise CompileError("compiler reported success but produced no output")
            return single.read_bytes(), _pdf_page_count(single)

        pages = sorted(workdir.glob(f"out-*.{_EXTENSIONS[fmt]}"))
        if not pages:
            raise CompileError("compiler reported success but produced no output")
        return pages[0].read_bytes(), len(pages)


def _pdf_page_count(path: Path) -> int:
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover
        raise CompileError("pypdf is required to count pages") from exc
    try:
        return len(PdfReader(str(path)).pages)
    except Exception as exc:
        raise CompileError(f"could not read produced pdf: {exc}") from exc
