"""Ephemeral retrieval over local source passages with optional local synthesis."""

import json
import math
import re
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from pydantic import Field, TypeAdapter, ValidationError

from mudhakir.config import Settings
from mudhakir.errors import StudyError
from mudhakir.llm import provider
from mudhakir.llm.base import HTTPProvider, LLMProvider, Unavailable
from mudhakir.llm.engine import Engine
from mudhakir.schemas import Source, Strict, Text
from mudhakir.text.arabic import compare
from mudhakir.text.chunk import Chunk

from .run import _template, read_parts
from .summarize import sentences


class Passage(Strict):
    file: Text
    source: Source
    text: Text


class Answer(Strict):
    answer: str
    citations: list[Passage]
    generated: bool = False


class Draft(Strict):
    answer: Text
    references: list[int]


class Query(Strict):
    question: Text = Field(max_length=800)
    passages: list[Passage] = Field(min_length=1, max_length=5000)
    limit: int = Field(default=3, ge=1, le=8)
    generate: bool = False


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class OllamaEmbeddings:
    def __init__(self, cfg: Settings, model: str):
        # Do not inherit a cloud provider's URL or its credentials.
        local = Settings.model_validate(
            {"model": model, "base_url": cfg.base_url if cfg.provider == "ollama" else ""}
        )
        if local.remote:
            raise StudyError("التضمينات محلية فقط / Local embeddings only")
        self.http = HTTPProvider(local)

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = []
        for i in range(0, len(texts), 24):
            batch = texts[i : i + 24]
            data = self.http.post(
                "/api/embed",
                {"model": self.http.settings.model, "input": batch, "truncate": True},
                {},
            )
            try:
                values = TypeAdapter(list[list[float]]).validate_python(
                    data.get("embeddings"), strict=True
                )
            except ValidationError:
                raise StudyError("تعذّرت قراءة التضمينات / Malformed embeddings") from None
            if len(values) != len(batch):
                raise StudyError("تضمينات ناقصة / Missing embeddings")
            vectors.extend(values)
        return vectors


def library(path: Path, cfg: Settings) -> list[Passage]:
    return [
        Passage(
            file=path.name,
            source=Source(
                chunk=p.id,
                page=p.page if path.suffix.lower() == ".pdf" else None,
                heading=p.heading,
            ),
            text=p.original,
        )
        for p in read_parts(path, cfg)
    ]


_STOP = set(
    compare(
        "ما ماذا لماذا كيف في هو هي الذي التي هل من إلى على عن عند بين أو و هذا هذه اشرح عرف what is the of how does are a an le la les est de que du"
    ).split()
)


def words(text: str) -> list[str]:
    return [
        re.sub(r"^و?ال(?=.{3})", "", s)
        for s in re.findall(r"\w+", compare(text))
        if s not in _STOP and len(s) > 1
    ]


def lexical(question: str, passages: list[Passage]) -> list[float]:
    documents = [words(p.text) for p in passages]
    df: Counter[str] = Counter()
    for tokens in documents:
        df.update(set(tokens))

    def vector(tokens: list[str]) -> dict[str, float]:
        return {
            term: (1 + math.log(n)) * (1 + math.log((len(documents) + 1) / (1 + df[term])))
            for term, n in Counter(tokens).items()
        }

    q = vector(words(question))
    norm = math.hypot(*q.values())
    scores = []
    for doc in documents:
        d = vector(doc)
        dot = sum(d.get(k, 0) * v for k, v in q.items())
        scores.append(dot / (norm * math.hypot(*d.values()) or 1))
    return scores


def rank(request: Query, embedder: Embedder | None = None) -> list[Passage]:
    passages = request.passages
    scores = lexical(request.question, passages)
    if embedder:
        vectors = embedder.embed([request.question, *[p.text for p in passages]])
        if len(vectors) != len(passages) + 1 or any(
            not v or len(v) != len(vectors[0]) or not all(map(math.isfinite, v)) for v in vectors
        ):
            raise StudyError("أبعاد تضمين غير متوافقة / Invalid embedding vectors")
        question = vectors[0]
        for i, vec in enumerate(vectors[1:]):
            cos = sum(a * b for a, b in zip(question, vec, strict=True)) / (
                math.hypot(*question) * math.hypot(*vec) or 1
            )
            scores[i] = 0.35 * scores[i] + 0.65 * max(0, cos - 0.35)
    ranked = sorted(zip(scores, passages, strict=True), key=lambda item: -item[0])
    seen = set()
    selected = []
    for score, p in ranked:
        if score <= 0:
            break
        key = compare(p.text)
        if key in seen:
            continue
        seen.add(key)
        selected.append(p)
        if len(selected) == request.limit:
            break
    return selected


def excerpt(query: str, p: Passage) -> Passage:
    keys = set(words(query))

    def relevance(s: str) -> float:
        parts = words(s)
        return len(keys.intersection(parts)) / math.sqrt(len(parts) or 1)

    best = max(sentences(p.text) or [p.text], key=relevance)
    return p.model_copy(update={"text": best})


def ask(
    request: Query,
    cfg: Settings,
    *,
    embedder: Embedder | None = None,
    model: LLMProvider | None = None,
    warn: Callable[[str], None] = print,
) -> Answer:
    if request.generate and cfg.remote and not (cfg.provider == "groq" and cfg.allow_remote):
        raise StudyError(
            "يلزم السماح الصريح لـ Groq أو استخدام نموذج محلي / Use local generation or explicitly allow Groq"
        )
    hits = rank(request, embedder)
    empty = Answer(
        answer={
            "ar": "لم أجد دليلًا كافيًا في المصادر.",
            "en": "No supporting passage found.",
            "fr": "Aucun passage pertinent.",
        }[cfg.lang],
        citations=[],
    )
    if not hits:
        return empty
    if request.generate:
        evidence = {i: p.text[:3500] for i, p in enumerate(hits, 1)}
        payload = json.dumps(
            {"question": request.question, "evidence": evidence}, ensure_ascii=False
        )
        engine = Engine(cfg, model or provider(cfg, warn), None, warn)
        try:
            draft = engine.run(Chunk("qa", 1, "", payload), "ask", _template("ask"), {}, Draft)
        except Unavailable:
            draft = None
        if draft and not draft.references:
            return empty
        if draft and all(i in evidence for i in draft.references):
            cited = [hits[i - 1] for i in dict.fromkeys(draft.references)]
            return Answer(answer=draft.answer, citations=cited, generated=True)
        warn("تعذّر توثيق التوليد، نعرض المقتطفات / Showing excerpts instead")
    excerpts = [excerpt(request.question, p) for p in hits]
    return Answer(answer=excerpts[0].text, citations=excerpts)
