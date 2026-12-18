import logging
import re
from collections.abc import Callable, Iterator
from pathlib import Path

from pypdf import PdfReader

from mudhakir.errors import StudyError


def selection(spec: str, total: int) -> list[int]:
    """One-based page numbers, in reading order. Accept Arabic digits and commas."""
    if not spec.strip():
        return list(range(1, total + 1))
    selected: set[int] = set()
    for token in spec.replace("،", ",").split(","):
        m = re.fullmatch(r"\s*(\d{1,8})\s*(?:[-–]\s*(\d{0,8}))?\s*", token)
        if m:
            first = int(m[1])
            last = first if m[2] is None else int(m[2] or total)
            if 1 <= first <= last <= total:
                selected.update(range(first, last + 1))
                continue
        raise StudyError(f"اختر صفحات ضمن 1–{total} مثل 1-3,5 / Invalid PDF page range (1–{total})")
    return sorted(selected)


def pages(
    path: Path,
    ocr: bool = False,
    spec: str = "",
    progress: Callable[[int, int], None] | None = None,
) -> Iterator[tuple[int, str]]:
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    from .ocr import recognize

    try:
        with path.open("rb") as src:
            reader = PdfReader(src)
            if reader.is_encrypted:
                raise StudyError("ملف مشفر / Encrypted PDF")
            selected = selection(spec, len(reader.pages))
            chars = 0
            for n, i in enumerate(selected, 1):
                text = reader.pages[i - 1].extract_text() or ""
                if not text.strip() and ocr:
                    text = recognize(path, i)
                chars += len(text)
                if chars > 24_000_000:
                    raise StudyError(
                        "النص طويل جدًا، حدّد نطاق صفحات أصغر / Select a smaller page range"
                    )
                if progress:
                    progress(n, len(selected))
                yield i, text
    except StudyError:
        raise
    except Exception:
        raise StudyError("تعذّرت قراءة PDF، تحقق من الملف / Cannot read PDF") from None


def read(path: Path, ocr: bool = False) -> list[str]:
    return [text for _, text in pages(path, ocr)]
