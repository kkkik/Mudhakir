import json
from io import BytesIO
from pathlib import Path

import pytest

from mudhakir.config import Settings
from mudhakir.errors import StudyError
from mudhakir.llm.mock import MockProvider
from mudhakir.server import analyze, analyze_stream, answer, web_settings


def test_stream_limit():
    cfg = Settings(max_mb=1)
    with pytest.raises(StudyError, match="Incomplete"):
        analyze_stream(BytesIO(b"a"), 10, {"ext": "md"}, cfg)
    with pytest.raises(StudyError, match="size"):
        analyze_stream(BytesIO(), 1024**2 + 1, {"ext": "pdf"}, cfg)
    data = Path("examples/sample_ar.pdf").read_bytes()
    result = json.loads(
        analyze(data, {"ext": "pdf", "summary": "1", "points": "1", "pages": "١"}, cfg)
    )
    assert len(result["passages"]) == 1
    assert result["total"] == 2 and not result["study"]["quiz"]
    assert len(result["study"]["summary"]) == 1


def test_no_inherited_consent():
    cfg = Settings(provider="groq", allow_remote=True)
    assert not web_settings(cfg, {}).allow_remote
    for params in [
        {"model": "1"},
        {"groq": "1"},
        {"groq": "1", "consent": "1", "groq_model": "?url"},
    ]:
        with pytest.raises(StudyError):
            web_settings(cfg, params)
    opt = {"groq": "1", "consent": "1", "groq_model": "my-model"}
    fresh = web_settings(Settings(base_url="http://localhost:8888"), opt)
    assert (
        fresh.allow_remote
        and fresh.provider == "groq"
        and fresh.model == "my-model"
        and not fresh.base_url
    )


def test_manual_groq_consent(monkeypatch):
    fake = MockProvider('{"points":["الطاقة مهمة"]}', '{"answer":"الطاقة","references":[1]}')

    def model(cfg, warn):
        assert cfg.provider == "groq" and cfg.allow_remote
        return fake

    monkeypatch.setattr("mudhakir.tasks.run.provider", model)
    monkeypatch.setattr("mudhakir.tasks.ask.provider", model)
    data = "الطاقة مهمة.".encode()
    opts = {"groq": "1", "consent": "1", "ext": "txt", "summary": "1"}
    result = json.loads(analyze(data, opts, Settings()))
    assert result["study"]["summary"][0]["text"] == "الطاقة مهمة"
    raw = json.dumps(
        {"question": "ما الطاقة؟", "passages": result["passages"], "generate": True}
    ).encode()
    with pytest.raises(StudyError):
        answer(raw, Settings(provider="groq", allow_remote=True))
    assert json.loads(answer(raw, Settings(), opts))["generated"]
    assert len(fake.calls) == 2
