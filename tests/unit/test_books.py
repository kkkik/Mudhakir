import json
from pathlib import Path

import pytest
from pypdf import PdfReader, PdfWriter
from typer.testing import CliRunner

from mudhakir.cli import app
from mudhakir.config import Settings
from mudhakir.errors import StudyError
from mudhakir.ingest.pdf import selection
from mudhakir.llm.mock import MockProvider
from mudhakir.tasks.run import read_parts, study
from mudhakir.text.chunk import Chunk


def test_ranges():
    assert selection("٢-٤، ۳, 9-", 10) == [2, 3, 4, 9, 10]
    assert selection("", 2) == [1, 2]
    for spec in ("0", "25", "2-1", "-5", "-", ",", "2,,3", "4-9999999999"):
        with pytest.raises(StudyError):
            selection(spec, 10)
    assert Settings().file_limit("pdf") == 200
    assert Settings(max_mb=2).file_limit("pdf") == 2
    assert Settings(max_pdf_mb=80).file_limit("pdf") == 80
    assert Settings().file_limit("docx") == 25
    with pytest.raises(StudyError):
        read_parts(Path("examples/water.md"), Settings(), "1")


def test_real_pages(tmp_path):
    doc = PdfWriter()
    page = PdfReader("examples/sample_ar.pdf").pages[0]
    for _ in range(38):
        doc.add_page(page)
    doc.write(tmp_path / "كتاب.pdf")
    result = CliRunner().invoke(
        app,
        [
            "summarize",
            str(tmp_path / "كتاب.pdf"),
            "--pages",
            "٣٥-٣٧,38",
            "--progress",
            "--offline",
            "--format",
            "json",
        ],
    )
    assert result.exit_code == 0
    assert "4/4" in result.stderr
    assert json.loads(result.stdout)["summary"][0]["source"]["page"] == 35
    assert read_parts(tmp_path / "كتاب.pdf", Settings())[-1].page == 38


def test_budget_spans_book(tmp_path):
    parts = [
        Chunk(f"c{i:04}", i, "عنوان", f"المصطلح {i} هو تعريف {i}. فكرة ثانية.")
        for i in range(1, 2002)
    ]
    path = tmp_path / "كتاب.pdf"
    cfg = Settings(provider="mock")
    doc = study(path, cfg, "summary", parts=parts)
    assert len(doc.summary) == 12
    assert [doc.summary[i].source.page for i in (0, -1)] == [1, 2001]
    assert len(study(path, cfg, "summary", parts=parts[:3], max_points=0).summary) == 4
    one = study(path, cfg, "summary", parts=parts, max_points=1)
    assert len(one.summary) == 1
    m = MockProvider(*[json.dumps({"points": [str(i)]}) for i in range(4)])
    study(path, cfg, "summary", parts=parts, model=m, max_points=4)
    assert len(m.calls) == 4 and "2001" in m.calls[-1]
    for opts in [{"focus": "بحر"}, {"max_points": -2}]:
        with pytest.raises(StudyError):
            study(path, cfg, "summary", parts=parts, **opts)


def test_focus():
    result = study(Path("examples/water.md"), Settings(), "summary", focus="التَّسَرُّب", offline=True)
    assert result.summary and all(p.source.chunk == "c0002" for p in result.summary)
