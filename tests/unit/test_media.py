import json
import tempfile
from io import BytesIO
from pathlib import Path

import pytest
from docx import Document
from pypdf import PdfWriter

from mudhakir.config import Settings
from mudhakir.errors import StudyError
from mudhakir.export.document import document
from mudhakir.export.markdown import render
from mudhakir.ingest import extract
from mudhakir.server import analyze
from mudhakir.tasks.run import study


def test_glossary():
    doc = study(Path("examples/sample_ar.pdf"), Settings(), "glossary")
    assert doc.glossary[0].term == "التبخر" and doc.glossary[0].source.page == 1
    assert "الهطول" in render(doc)
    output = Document(BytesIO(document(doc, "docx")))
    assert any("التكاثف" in p.text for p in output.paragraphs)


def test_upload(tmp_path, monkeypatch):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    data = Path("examples/water.md").read_bytes()
    result = json.loads(analyze(data, {"ext": "md", "count": "2"}, Settings()))
    assert len(result["study"]["quiz"]) == 2 and "الملخص" in result["md"]
    with pytest.raises(StudyError):
        analyze(data, {"ext": "md", "model": "1"}, Settings(provider="openai", allow_remote=True))
    with pytest.raises(StudyError):
        analyze(data, {"ext": "other"}, Settings())
    assert not list(tmp_path.iterdir())


def test_ocr_page_selection(tmp_path, monkeypatch):
    file = tmp_path / "scan.pdf"
    writer = PdfWriter()
    writer.add_blank_page(600, 800)
    writer.write(str(file))
    with pytest.raises(StudyError):
        extract(file)
    monkeypatch.setattr("mudhakir.ingest.ocr.recognize", lambda f, i: f"محتوى الصفحة {i}")
    assert extract(file, ocr=True)[0].text == "محتوى الصفحة 1"


def test_missing_audio_model(tmp_path):
    file = tmp_path / "audio.wav"
    file.write_bytes(b"")
    with pytest.raises(StudyError, match="whisper-model"):
        extract(file)


def test_prompt_versions_and_sample():
    root = Path("src/mudhakir")
    for file in (root / "prompts").glob("*.md"):
        assert file.read_text().startswith("---\nversion: ")
    assert (root / "web/example.md").read_bytes() == Path("examples/water.md").read_bytes()


def test_partial_model_avoids_network_fallback(tmp_path):
    file = tmp_path / "audio.mp3"
    file.touch()
    (tmp_path / "model.bin").touch()
    with pytest.raises(StudyError, match="whisper-model"):
        extract(file, whisper_model=str(tmp_path))
