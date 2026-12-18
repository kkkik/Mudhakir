import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from mudhakir.cli import app
from mudhakir.config import Settings
from mudhakir.errors import StudyError
from mudhakir.llm.mock import MockProvider
from mudhakir.tasks.ask import OllamaEmbeddings, Query, ask, library


@pytest.fixture
def query():
    passages = []
    for name in ["geometry.md", "sample_ar.pdf"]:
        passages.extend(library(Path("examples") / name, Settings()))
    return Query(question="ما هو التَبَخُّر؟", passages=passages)


def test_local_qa(query):
    result = ask(query, Settings())
    assert "بخار" in result.answer and not result.generated
    assert result.citations[0].file == "sample_ar.pdf"
    assert result.citations[0].source.page == 1
    query.question = "ما هي البراكين؟"
    assert not ask(query, Settings()).citations


def test_reference_integrity(query):
    query.generate = True
    cfg = Settings(provider="mock")
    m = MockProvider('{"answer":"تحول السائل إلى بخار","references":[1]}')
    result = ask(query, cfg, model=m)
    assert result.generated and result.citations[0].file == "sample_ar.pdf"
    assert "القطر" not in m.calls[0]
    other = MockProvider('{"answer":"غير موثوق","references":[123]}')
    assert not ask(query, cfg, model=other).generated
    assert not ask(query, cfg, model=MockProvider('{"answer":"لا أعرف","references":[]}')).citations
    with pytest.raises(StudyError):
        ask(query, Settings(provider="openai", allow_remote=True))


def test_vectors(query, monkeypatch):
    embedding = OllamaEmbeddings(Settings(), "test-local")
    query.question = "ما الشكل المستدير؟"
    monkeypatch.setattr(
        embedding.http,
        "post",
        lambda *_: {"embeddings": [[1.0, 0.0], [1.0, 0.0], [0.0, 1.0], [0.0, 1.0]]},
    )
    assert ask(query, Settings(), embedder=embedding).citations[0].file == "geometry.md"
    for values in [[], ["bad"], [[1.0], [1.0], [1.0], [0.0, 1.0]]]:
        monkeypatch.setattr(embedding.http, "post", lambda *_, v=values: {"embeddings": v})
        with pytest.raises(StudyError):
            ask(query, Settings(), embedder=embedding)
    with pytest.raises(StudyError):
        OllamaEmbeddings(Settings(), "provider-cloud")
    with pytest.raises(StudyError):
        OllamaEmbeddings(Settings(base_url="https://example.com"), "m")


def test_ask_command():
    result = CliRunner().invoke(
        app, ["ask", "ما الهطول؟", "examples/geometry.md", "examples/water.md", "--format", "json"]
    )
    assert result.exit_code == 0
    assert json.loads(result.stdout)["citations"][0]["file"] == "water.md"


def test_local_web_round_trip():
    from mudhakir.server import analyze, answer

    raw = analyze(
        Path("examples/sample_ar.pdf").read_bytes(), {"ext": "pdf", "read": "1"}, Settings()
    )
    query = {"question": "ما هو الهطول؟", **json.loads(raw)}
    result = json.loads(answer(json.dumps(query).encode(), Settings()))
    assert "السحب" in result["answer"]
    assert result["citations"][0]["source"]["page"] == 1
