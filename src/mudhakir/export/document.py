from html import escape, unescape
from importlib import import_module
from io import BytesIO

from docx import Document
from docx.oxml import OxmlElement
from docx.shared import Pt

from mudhakir.errors import StudyError
from mudhakir.schemas import Study

from .markdown import render


def document(doc: Study, fmt: str) -> bytes:
    rtl = doc.language == "ar"
    direction = "rtl" if rtl else "ltr"
    rows = [
        (len(s) - len(s.lstrip("#")), unescape(s.lstrip("# ").replace("**", "")))
        for s in render(doc).splitlines()
        if s.strip()
    ]
    if fmt == "docx":
        file = Document()
        for level, text in rows:
            p = file.add_heading("", min(level, 2)) if level else file.add_paragraph()
            if rtl:
                p._p.get_or_add_pPr().append(OxmlElement("w:bidi"))
            run = p.add_run(text)
            run.font.name = "Noto Naskh Arabic"
            run.font.size = Pt(18 if level else 13)
            run.font.rtl = rtl
        buf = BytesIO()
        file.save(buf)
        return buf.getvalue()
    body = ""
    for level, text in rows:
        tag = "h2" if level else "p"
        body += f"<{tag}>{escape(text)}</{tag}>"
    # Never load user-authored Markdown links, resources or HTML.
    css = """@page {size:A4; margin:20mm} body {font:14pt/1.65 'Noto Naskh Arabic',serif;color:#142e30}
    h2{color:#0a6658;break-after:avoid}p{margin:6pt 0;overflow-wrap:anywhere}"""
    try:
        html = import_module("weasyprint").HTML
        return bytes(
            html(string=f'<html dir="{direction}"><style>{css}</style>{body}</html>').write_pdf()
        )
    except Exception:
        raise StudyError("تعذّر إنشاء PDF، تحقق من المكتبات / Install PDF extra and Pango") from None
