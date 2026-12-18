from collections.abc import Callable
from importlib.resources import files
from pathlib import Path
from typing import Any

from mudhakir.cache import Cache
from mudhakir.config import Settings
from mudhakir.errors import StudyError
from mudhakir.ingest import extract
from mudhakir.llm import provider
from mudhakir.llm.base import LLMProvider, Unavailable
from mudhakir.llm.engine import Engine
from mudhakir.schemas import MCQ, Card, Cards, Flashcard, Note, Quiz, Source, Study, Summary
from mudhakir.text.arabic import compare, display
from mudhakir.text.chunk import Chunk, chunks
from mudhakir.text.normalize import normalize

from .flashcards import cloze
from .glossary import terms
from .quiz import multiple_choice
from .summarize import extractive


def _template(kind: str) -> str:
    return files("mudhakir").joinpath("prompts", kind + ".md").read_text(encoding="utf8")


def _shown(value: Any, part: Chunk, cfg: Settings) -> Any:
    if isinstance(value, str):
        return display(value, part.original, cfg.keep_digits, cfg.keep_marks)
    if isinstance(value, list):
        return [_shown(v, part, cfg) for v in value]
    if isinstance(value, dict):
        return {k: _shown(v, part, cfg) for k, v in value.items()}
    return value


def read_parts(path: Path, cfg: Settings) -> list[Chunk]:
    return chunks(
        normalize(
            extract(path, cfg.max_mb, ocr=cfg.ocr, whisper_model=cfg.whisper_model, lang=cfg.lang)
        ),
        cfg.chunk_size,
        cfg.overlap,
    )


def study(
    path: Path,
    cfg: Settings,
    task: str,
    *,
    style: str = "medium",
    count: int = 10,
    difficulty: str = "medium",
    warn: Callable[[str], None] = print,
    model: LLMProvider | None = None,
    offline: bool = False,
    parts: list[Chunk] | None = None,
) -> Study:
    if (
        task not in ("summary", "flashcards", "quiz", "all", "glossary")
        or style not in ("short", "medium", "detailed")
        or difficulty not in ("easy", "medium", "hard")
        or not 1 <= count <= 500
    ):
        raise StudyError("خيارات المهمة غير صالحة / Invalid task options")
    if parts is None:
        parts = read_parts(path, cfg)
    engine = None
    if task != "glossary" and not offline and (model is not None or cfg.provider != "mock"):
        engine = Engine(cfg, model or provider(cfg, warn), Cache() if cfg.cache else None, warn)
    output = Study(style=style, language=cfg.lang)
    tasks = ["summary", "flashcards", "quiz"] if task == "all" else [task]
    if task in ("glossary", "all"):
        known: set[str] = set()
        for part in parts:
            origin = Source(
                chunk=part.id,
                page=part.page if path.suffix.lower() == ".pdf" else None,
                heading=part.heading,
            )
            for term in terms(part, origin, cfg):
                if compare(term.term) not in known:
                    output.glossary.append(term)
                    known.add(compare(term.term))
        if task == "glossary":
            tasks = []
    pool: list[str] = []
    for kind in tasks:
        template = _template(kind)
        seen: set[str] = set()
        for index, part in enumerate(parts):
            source = Source(
                chunk=part.id,
                page=part.page if path.suffix.lower() == ".pdf" else None,
                heading=part.heading,
            )
            left = count - len(seen)
            if kind != "summary" and left <= 0:
                break
            quota = (left + len(parts) - index - 1) // (len(parts) - index)
            response: Summary | Cards | Quiz | None = None
            if engine:
                try:
                    if kind == "summary":
                        response = engine.run(part, kind, template, {"style": style}, Summary)
                    elif kind == "flashcards":
                        response = engine.run(part, kind, template, {"count": quota}, Cards)
                    else:
                        response = engine.run(
                            part, kind, template, {"count": quota, "difficulty": difficulty}, Quiz
                        )
                except Unavailable:
                    if cfg.provider != "ollama" or cfg.remote:
                        raise
                    warn(
                        "تعذّر الوصول إلى Ollama، استُخدم الاستخراج المحلي / Ollama unavailable, using local extraction"
                    )
                    engine = None
                if engine and response is None:
                    continue
            if not engine:
                if kind == "summary":
                    response = extractive(part.text, style)
                else:
                    local = cloze(part.text)
                    if not local:
                        continue
                    if kind == "flashcards":
                        response = Cards(items=local)
                    else:
                        if not pool:
                            pool = [c.answer for p in parts for c in cloze(p.text)]
                        questions = [
                            q
                            for i, c in enumerate(local)
                            if (q := multiple_choice(c, pool, index + i))
                        ]
                        if not questions:
                            continue
                        response = Quiz(items=questions)
            if isinstance(response, Summary):
                for s in response.points[: {"short": 1, "medium": 3, "detailed": 6}[style]]:
                    if compare(s) not in seen:
                        output.summary.append(Note(text=_shown(s, part, cfg), source=source))
                        seen.add(compare(s))
            elif response:
                for item in response.items:
                    key = compare(item.question)
                    if key in seen:
                        continue
                    fields = _shown(item.model_dump(), part, cfg)
                    if isinstance(item, Card):
                        output.flashcards.append(Flashcard(**fields, source=source))
                    else:
                        output.quiz.append(MCQ(**fields, source=source))
                    seen.add(key)
                    if len(seen) >= count:
                        break
        if kind != "summary" and len(seen) < count:
            warn(
                f"{kind} {len(seen)}/{count} المادة أو الاستجابات غير كافية / Insufficient content or valid responses"
            )
    if not (output.summary or output.flashcards or output.quiz or output.glossary):
        raise StudyError(
            "لا توجد نتائج صالحة، راجع المادة أو النموذج / No valid output, check input or model"
        )
    return output
