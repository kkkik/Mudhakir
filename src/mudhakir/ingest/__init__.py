from dataclasses import dataclass
from pathlib import Path

from mudhakir.errors import StudyError

from . import docx, pdf, text


@dataclass(frozen=True)
class Page:
    number: int
    text: str


def ingest(path: Path, max_mb: int = 25) -> Path:
    try:
        if not path.is_file() or path.stat().st_size > max_mb * 1024**2:
            raise StudyError("ملف مفقود أو كبير جدًا / File missing or too large")
    except OSError:
        raise StudyError("تعذّر فتح الملف / Cannot open file") from None
    return path


def extract(
    path: Path, max_mb: int = 25, *, ocr: bool = False, whisper_model: str = "", lang: str = "ar"
) -> list[Page]:
    path = ingest(path, max_mb)
    try:
        match path.suffix.lower():
            case ".txt" | ".md":
                data = text.read(path)
            case ".pdf":
                data = pdf.read(path, ocr)
            case ".wav" | ".mp3" | ".m4a" | ".flac" | ".ogg" | ".webm":
                from . import audio

                data = audio.read(path, whisper_model, lang)
            case ".docx":
                data = docx.read(path, max_mb * 1024**2)
            case _:
                raise StudyError("صيغة غير مدعومة / Unsupported format")
    except StudyError:
        raise
    except Exception:
        raise StudyError(
            "تعذّر قراءة المستند، تحقق من الصيغة والترميز / Invalid document or encoding"
        ) from None
    pages = [Page(i, t) for i, t in enumerate(data, 1) if t.strip()]
    if not pages:
        raise StudyError("لا يوجد نص، قد تحتاج إلى OCR / No text, OCR may be needed")
    return pages
