import logging
from pathlib import Path

from pypdf import PdfReader

from mudhakir.errors import StudyError


def read(path: Path) -> list[str]:
    # Parser warnings may include fragments of malformed input.
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    with path.open("rb") as src:
        reader = PdfReader(src)
        if reader.is_encrypted:
            raise StudyError("ملف مشفر / Encrypted PDF")
        return [page.extract_text() or "" for page in reader.pages]
