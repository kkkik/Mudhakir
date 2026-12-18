import logging
from pathlib import Path

from pypdf import PdfReader

from mudhakir.errors import StudyError


def read(path: Path, ocr: bool = False) -> list[str]:
    # Parser warnings may include fragments of malformed input.
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    with path.open("rb") as src:
        reader = PdfReader(src)
        if reader.is_encrypted:
            raise StudyError("ملف مشفر / Encrypted PDF")
        from .ocr import recognize

        out = []
        for i, page in enumerate(reader.pages, 1):
            text = page.extract_text() or ""
            if not text.strip() and ocr:
                text = recognize(path, i)
            out.append(text)
        return out
