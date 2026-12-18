from pathlib import Path
from zipfile import ZipFile

from docx import Document
from docx.text.paragraph import Paragraph

from mudhakir.errors import StudyError


def read(path: Path, limit: int) -> list[str]:
    with ZipFile(path) as archive:
        if sum(i.file_size for i in archive.infolist()) > limit * 8:
            raise StudyError("مستند كبير بعد فك الضغط / Expanded DOCX exceeds limit")
    lines = []
    for item in Document(str(path)).iter_inner_content():
        if isinstance(item, Paragraph):
            style = item.style.name if item.style else ""
            lines.append(("# " if style.startswith("Heading") else "") + item.text)
        else:
            lines.extend(" | ".join(c.text for c in row.cells) for row in item.rows)
    return ["\n".join(lines)]
