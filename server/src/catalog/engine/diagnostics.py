"""Turn compiler output into structured diagnostics.

Typst prints diagnostics to stderr in a small, stable shape:

    error: unknown variable: total
      ┌─ main.typ:14:3
      │

A string blob would be enough for a human and useless for anything else. The
same array feeds the CLI, the web UI, and the repair loop that will drive
template authoring, so the structure is a requirement rather than a nicety.
"""

from __future__ import annotations

import re

from catalog.engine.base import Diagnostic, Severity

_HEADER = re.compile(r"^(?P<severity>error|warning):\s*(?P<message>.+)$")
_LOCATION = re.compile(r"^\s*[┌├╭]─\s*(?P<file>[^:\s]+):(?P<line>\d+):(?P<col>\d+)\s*$")


def parse(stderr: str) -> tuple[Diagnostic, ...]:
    diagnostics: list[Diagnostic] = []
    pending: tuple[Severity, str] | None = None

    for raw in stderr.splitlines():
        line = raw.rstrip()
        header = _HEADER.match(line)
        if header:
            severity = header.group("severity")
            pending = (
                "warning" if severity == "warning" else "error",
                header.group("message").strip(),
            )
            diagnostics.append(Diagnostic(message=pending[1], severity=pending[0]))
            continue

        location = _LOCATION.match(line)
        if location and diagnostics and diagnostics[-1].file is None:
            current = diagnostics[-1]
            diagnostics[-1] = Diagnostic(
                message=current.message,
                severity=current.severity,
                file=location.group("file"),
                line=int(location.group("line")),
                col=int(location.group("col")),
            )

    if not diagnostics and stderr.strip():
        # Unstructured failure. Keep the first line, it is usually the cause.
        first = next(line for line in stderr.splitlines() if line.strip())
        diagnostics.append(Diagnostic(message=first.strip()))

    return tuple(diagnostics)


def summary(diagnostics: tuple[Diagnostic, ...]) -> str:
    errors = [item for item in diagnostics if item.severity == "error"]
    if not errors:
        return "compile failed"
    first = errors[0]
    where = f"{first.file}:{first.line}" if first.file and first.line else ""
    return f"{where + ': ' if where else ''}{first.message}"
