from mudhakir.errors import StudyError
from mudhakir.schemas import Study

from . import anki, json, markdown


def render(doc: Study, fmt: str) -> str:
    match fmt:
        case "md":
            return markdown.render(doc)
        case "json":
            return json.render(doc)
        case "anki" | "csv":
            return anki.render(doc)
        case _:
            raise StudyError("تنسيق غير مدعوم / Unsupported output format")
