"""OCR one page at a time. No rendered page is saved in the project."""

import subprocess
from importlib import import_module
from io import BytesIO
from pathlib import Path

from mudhakir.errors import StudyError


def recognize(path: Path, page: int) -> str:
    try:
        tess = import_module("pytesseract")
        image = import_module("PIL.Image")
        png = subprocess.run(
            [
                "pdftoppm",
                "-f",
                str(page),
                "-l",
                str(page),
                "-singlefile",
                "-scale-to",
                "2700",
                "-png",
                str(path.resolve()),
            ],
            capture_output=True,
            check=True,
            timeout=60,
        ).stdout
        with image.open(BytesIO(png)) as frame:
            return str(
                tess.image_to_string(frame, lang="ara", config="--psm 6", timeout=100)
            ).strip()
    except Exception:
        raise StudyError(
            "تعذّر التعرف الضوئي، ثبّت حزمة ocr وبيانات العربية / Check OCR extra, pdftoppm and Tesseract ara"
        ) from None
