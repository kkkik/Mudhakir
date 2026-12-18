import re
from collections.abc import Iterable
from dataclasses import dataclass

from mudhakir.errors import StudyError
from mudhakir.ingest import Page
from mudhakir.text.arabic import process


@dataclass(frozen=True)
class Chunk:
    id: str
    page: int
    heading: str
    original: str

    @property
    def text(self) -> str:
        return process(self.original)


def chunks(pages: Iterable[Page], size: int = 450, overlap: int = 35) -> list[Chunk]:
    """Bound windows by page and heading, preferring sentence endings."""
    if not 0 <= overlap < size:
        raise StudyError("التداخل أكبر من المسموح / Invalid overlap")
    result: list[Chunk] = []
    heading = ""
    previous = 0
    for page in pages:
        if page.number > previous + 1:
            heading = ""
        previous = page.number
        body: list[str] = []

        def flush(number: int, heading: str, body: list[str]) -> None:
            words = " ".join(body).split()
            start = 0
            while start < len(words):
                end = min(start + size, len(words))
                if end < len(words):
                    lower = start + max(overlap, size // 2)
                    end = next(
                        (
                            i
                            for i in range(end, lower, -1)
                            if words[i - 1].endswith((".", "!", "؟", "?", "؛"))
                        ),
                        end,
                    )
                result.append(
                    Chunk(f"c{len(result) + 1:04d}", number, heading, " ".join(words[start:end]))
                )
                if end == len(words):
                    break
                start = end - overlap
            body.clear()

        for line in page.text.splitlines():
            title = re.match(r"^#{1,6}\s+(.+)$", line) or re.match(r"^(.+?)\s*#{1,6}$", line)
            if title or (
                len(line) < 85
                and (line.endswith(":") or re.match(r"^(الفصل|الوحدة|المبحث|الدرس)\s", line))
            ):
                flush(page.number, heading, body)
                heading = title[1].strip() if title else line.rstrip(":")
            else:
                body.append(line)
        flush(page.number, heading, body)
    if not result:
        raise StudyError("لا يوجد متن للدراسة، جرّب OCR للصفحات المصوّرة / No study content, try OCR")
    return result
