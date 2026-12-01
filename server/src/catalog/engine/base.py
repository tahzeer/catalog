"""Engine contract.

An engine turns a template directory plus canonical JSON into bytes. It is the
only component allowed to execute a compile, and it is deliberately narrow so a
second implementation can be dropped in without touching the registry.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Protocol

Format = Literal["pdf", "svg", "png"]
Severity = Literal["error", "warning"]

CONTENT_TYPES: dict[str, str] = {
    "pdf": "application/pdf",
    "svg": "image/svg+xml",
    "png": "image/png",
}


@dataclass(frozen=True)
class Diagnostic:
    message: str
    severity: Severity = "error"
    file: str | None = None
    line: int | None = None
    col: int | None = None

    def to_dict(self) -> dict[str, object]:
        out: dict[str, object] = {"message": self.message, "severity": self.severity}
        if self.file:
            out["file"] = self.file
        if self.line is not None:
            out["line"] = self.line
        if self.col is not None:
            out["col"] = self.col
        return out


@dataclass(frozen=True)
class Limits:
    max_pages: int = 50
    max_bytes: int = 26_214_400
    wall_clock: float = 30.0
    max_rss_bytes: int = 900 * 1024 * 1024


@dataclass(frozen=True)
class CompileInput:
    """A scratch root, already unpacked, already containing the template files.

    The engine writes ``data.json`` into this root, so the caller must hand over
    a per-render copy. Never point this at the stored blob directory.
    """

    root: Path
    entry: str
    data_json: bytes
    format: Format = "pdf"
    epoch: int = 0
    font_paths: tuple[Path, ...] = ()
    package_path: Path | None = None
    limits: Limits = field(default_factory=Limits)


@dataclass(frozen=True)
class CompileOutput:
    data: bytes
    format: Format
    page_count: int
    duration_ms: int
    content_type: str
    diagnostics: tuple[Diagnostic, ...] = ()


@dataclass(frozen=True)
class Capabilities:
    formats: frozenset[str]


class EngineError(Exception):
    def __init__(self, message: str, diagnostics: tuple[Diagnostic, ...] = ()) -> None:
        super().__init__(message)
        self.diagnostics = diagnostics


class CompileError(EngineError):
    pass


class EngineLimitError(EngineError):
    pass


class Engine(Protocol):
    def id(self) -> str: ...

    def capabilities(self) -> Capabilities: ...

    async def compile(self, inp: CompileInput) -> CompileOutput: ...
