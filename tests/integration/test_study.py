import csv
import io
import json
from pathlib import Path

import pytest

from mudhakir.config import Settings
from mudhakir.errors import StudyError
from mudhakir.export import render
from mudhakir.llm.mock import MockProvider
from mudhakir.schemas import Study
from mudhakir.tasks.run import study


def single(tmp_path):
    path = tmp_path / "lesson.md"
    path.write_text("# العنوان\nالطَّاقَة ١٢ وحدة.")
    return path


def test_models(tmp_path):
    responses = [
        {"points": ["الطاقة 12 وحدة."]},
        {"items": [{"question": "كم؟", "answer": "12"}]},
        {
            "items": [
                {
                    "question": "كم؟",
                    "choices": ["11", "12", "13", "14"],
                    "correct": 1,
                    "explanation": "الطاقة 12 وحدة",
                }
            ]
        },
    ]
    m = MockProvider(*map(json.dumps, responses))
    doc = study(
        single(tmp_path),
        Settings(provider="mock", keep_digits=True, keep_marks=True),
        "all",
        count=1,
        model=m,
    )
    assert len(m.calls) == 3
    assert "١٢" in doc.summary[0].text and "الطَّ"[:3] in doc.summary[0].text
    assert doc.quiz[0].choices[1] == "١٢"
    assert doc.flashcards[0].source.chunk == "c0001"
    assert Study.model_validate_json(render(doc, "json")) == doc
    rows = list(csv.reader(io.StringIO(render(doc, "anki"))))
    assert len(rows) == 2 and rows[0][1] == "١٢ [c0001]"
    study(single(tmp_path), Settings(provider="mock"), "all", count=1, model=m)
    assert len(m.calls) == 3


def test_invalid(tmp_path):
    bad = MockProvider(
        json.dumps(
            {
                "items": [
                    {
                        "question": "ما؟",
                        "choices": ["أ", "ا", "ب", "ج"],
                        "correct": 0,
                        "explanation": "جواب",
                    }
                ]
            }
        )
    )
    warnings = []
    with pytest.raises(StudyError):
        study(single(tmp_path), Settings(provider="mock"), "quiz", model=bad, warn=warnings.append)
    assert len(bad.calls) == 4 and warnings


@pytest.mark.parametrize("style", ["short", "medium", "detailed"])
def test_styles(style):
    doc = study(
        Path("examples/sample_ar.pdf"), Settings(), "all", style=style, count=3, offline=True
    )
    assert len(doc.flashcards) == len(doc.quiz) == 3
    md = render(doc, "md")
    assert "p.1 · c0001" in md and "الماء" in md
    assert ("## دورة الماء" in md) == (style == "detailed")
    assert all(len(q.choices) == 4 for q in doc.quiz)
    with pytest.raises(StudyError):
        render(doc, "unknown")


def test_small(tmp_path):
    p = single(tmp_path)
    with pytest.raises(StudyError):
        study(p, Settings(), "quiz", offline=True)
    with pytest.raises(StudyError):
        study(p, Settings(), "summary", count=-1)
    with pytest.raises(StudyError):
        render(study(p, Settings(), "summary", offline=True), "anki")
