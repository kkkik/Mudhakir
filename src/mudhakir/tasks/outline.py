"""Bound work on long documents while retaining original chunk identifiers."""

import re
from collections.abc import Callable, Iterator
from pathlib import Path

from mudhakir.config import Settings
from mudhakir.errors import StudyError
from mudhakir.ingest import Page, ingest, pdf
from mudhakir.text.arabic import compare
from mudhakir.text.chunk import Chunk
from mudhakir.text.normalize import normalize

LIMITS = {"short": 4, "medium": 12, "detailed": 60}


def normalized_pdf(
    path: Path, cfg: Settings, spec: str, progress: Callable[[int, int], None] | None
) -> Iterator[Page]:
    ingest(path, cfg.file_limit("pdf"))
    group: list[Page] = []
    last = 0
    for number, text in pdf.pages(path, cfg.ocr, spec, progress):
        # Never compare headers across gaps selected by the reader.
        if group and (len(group) >= 32 or last + 1 != number):
            yield from normalize(group)
            group.clear()
        if text.strip():
            group.append(Page(number, text))
        last = number
    yield from normalize(group)


def focused(parts: list[Chunk], focus: str) -> list[Chunk]:
    if not focus.strip():
        return parts
    keys = set(re.findall(r"\w+", compare(focus)))
    result = []
    for p in parts:
        content = compare(p.heading + " " + p.original)
        if any(word in content for word in keys):
            result.append(p)
    if not result:
        raise StudyError("لم نجد موضوع التركيز في المقاطع / No passages match the focus")
    return result


def representative(parts: list[Chunk], limit: int) -> list[Chunk]:
    """Stratify in source order. Prefer definitions and section starts inside each bin."""
    if not limit or len(parts) <= limit:
        return parts

    def quality(index: int) -> int:
        p = parts[index]
        return (
            2 * int(bool(re.search(r" (هو|هي|يعني|تعني|is|est) ", p.original)))
            + int(index == 0 or p.heading != parts[index - 1].heading)
            + int(len(p.original) > 100)
        )

    if limit == 1:
        return [parts[max(range(len(parts)), key=quality)]]
    chosen = [parts[0]]
    for i in range(1, limit - 1):
        a = i * len(parts) // limit
        b = (i + 1) * len(parts) // limit
        chosen.append(parts[max(range(a, b), key=quality)])
    return [*chosen, parts[-1]]
