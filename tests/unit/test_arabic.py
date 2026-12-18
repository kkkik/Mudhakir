import json
from pathlib import Path

import pytest
from docx import Document

from mudhakir.errors import StudyError
from mudhakir.ingest import Page, extract
from mudhakir.text import arabic, normalize

gold = json.loads(Path("tests/golden/arabic.json").read_text())


@pytest.mark.parametrize("name,case", [(k, c) for k, v in gold.items() for c in v])
def test_golden(name, case):
    if name == "normalize":
        assert [
            p.text for p in normalize.normalize([Page(i, s) for i, s in enumerate(case[0])])
        ] == case[1]
    elif name == "display":
        assert arabic.display(*case[:2], True, True) == case[2]
    else:
        assert getattr(normalize if name == "clean" else arabic, name)(case[0]) == case[1]


def test_extract(tmp_path):
    for name in ["water.md", "sample_ar.pdf"]:
        pages = normalize.normalize(extract(Path("examples") / name))
        assert "التبخر" in pages[0].text
    doc = Document()
    doc.add_heading("الفصل")
    doc.add_table(rows=1, cols=1).cell(0, 0).text = "الطاقة"
    p = tmp_path / "درس.docx"
    doc.save(p)
    assert "الطاقة" in extract(p)[0].text
    p = tmp_path / "a.txt"
    p.write_text("واحد\fاثنان")
    assert extract(p)[1].number == 2
    with pytest.raises(StudyError):
        extract(p, 0)


@pytest.mark.parametrize("suffix", [".exe", ".docx", ".pdf", ".txt"])
def test_invalid(suffix, tmp_path):
    p = tmp_path / ("مدرسة" + suffix)
    p.write_bytes(b"")
    with pytest.raises(StudyError):
        extract(p)


def test_processing_does_not_change_spelling():
    assert arabic.process("أولى تجربة") == "أولى تجربة"
    assert arabic.compare("أولى تجربة") == arabic.compare("اولي تجربه")


def test_table_preserves_paragraph_order(tmp_path):
    doc = Document()
    doc.add_paragraph("قبل الجدول")
    table = doc.add_table(rows=2, cols=2)
    for row, values in zip(table.rows, [["البند", "القيمة"], ["الطول", "٢٣"]], strict=True):
        for cell, value in zip(row.cells, values, strict=True):
            cell.text = value
    doc.add_paragraph("بعد الجدول")
    path = tmp_path / "جدول القياسات.docx"
    doc.save(path)
    assert extract(path)[0].text.splitlines() == [
        "قبل الجدول",
        "البند | القيمة",
        "الطول | ٢٣",
        "بعد الجدول",
    ]
