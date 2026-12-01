from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from catalog.adapters.engine.base import CompileError, CompileInput, Limits
from catalog.adapters.engine.typst import TypstEngine

pytestmark = pytest.mark.skipif(shutil.which("typst") is None, reason="typst not installed")

TEMPLATE = """#let data = json("data.json")
#set page(paper: "a4", margin: 20mm)
= Invoice #data.number
#for line in data.lines [
  - #line
]
#pagebreak()
= Page two
"""


def make_template(tmp_path: Path, source: str = TEMPLATE) -> Path:
    root = tmp_path / "invoice"
    root.mkdir()
    (root / "main.typ").write_text(source)
    return root


def engine() -> TypstEngine:
    return TypstEngine(binary="typst", version="test")


async def test_pdf_compile_reports_pages_and_bytes(tmp_path: Path) -> None:
    root = make_template(tmp_path)
    out = await engine().compile(
        CompileInput(
            root=root,
            entry="main.typ",
            data_json=b'{"number":"INV-1","lines":["a","b"]}',
            format="pdf",
        )
    )
    assert out.format == "pdf"
    assert out.content_type == "application/pdf"
    assert out.page_count == 2
    assert out.data.startswith(b"%PDF")
    assert out.duration_ms >= 0


async def test_png_compile_counts_all_pages(tmp_path: Path) -> None:
    root = make_template(tmp_path)
    out = await engine().compile(
        CompileInput(
            root=root,
            entry="main.typ",
            data_json=b'{"number":"INV-1","lines":[]}',
            format="png",
        )
    )
    assert out.page_count == 2
    assert out.content_type == "image/png"
    assert out.data.startswith(b"\x89PNG")


async def test_compile_error_carries_structured_diagnostics(tmp_path: Path) -> None:
    root = make_template(tmp_path, source="#let x = undefined_thing\n")
    with pytest.raises(CompileError) as caught:
        await engine().compile(
            CompileInput(root=root, entry="main.typ", data_json=b"{}", format="pdf")
        )
    diagnostics = caught.value.diagnostics
    assert diagnostics
    assert diagnostics[0].severity == "error"
    assert diagnostics[0].file == "main.typ"
    assert diagnostics[0].line == 1


async def test_entry_outside_root_is_rejected(tmp_path: Path) -> None:
    root = make_template(tmp_path)
    with pytest.raises(CompileError):
        await engine().compile(
            CompileInput(root=root, entry="../escape.typ", data_json=b"{}", format="pdf")
        )


async def test_page_limit_is_enforced(tmp_path: Path) -> None:
    root = make_template(tmp_path)
    with pytest.raises(Exception) as caught:
        await engine().compile(
            CompileInput(
                root=root,
                entry="main.typ",
                data_json=b'{"number":"1","lines":[]}',
                format="pdf",
                limits=Limits(max_pages=1),
            )
        )
    assert "pages" in str(caught.value)


async def test_output_is_byte_identical_across_runs(tmp_path: Path) -> None:
    root = make_template(tmp_path)
    payload = b'{"number":"INV-1","lines":["a"]}'
    first = await engine().compile(
        CompileInput(root=root, entry="main.typ", data_json=payload, format="pdf")
    )
    second = await engine().compile(
        CompileInput(root=root, entry="main.typ", data_json=payload, format="pdf")
    )
    assert first.data == second.data
