"""واجهة مُذاكِر."""

import sqlite3
import sys
from pathlib import Path
from typing import Annotated, Any

import typer
from rich.console import Console
from rich.table import Table
from typer.core import TyperGroup

from mudhakir.config import load, set_option
from mudhakir.doctor import diagnostics
from mudhakir.errors import StudyError
from mudhakir.export import render
from mudhakir.export.document import document
from mudhakir.tasks.run import study


def warn(text: str) -> None:
    Console(stderr=True, markup=False, highlight=False).print(text, style="yellow")


class SafeGroup(TyperGroup):
    def main(self, *args: Any, **kwargs: Any) -> Any:
        kwargs["standalone_mode"] = False
        try:
            code = super().main(*args, **kwargs)
            if isinstance(code, int) and code:
                raise SystemExit(code)
            return code
        except StudyError as exc:
            warn(str(exc))
        except (OSError, sqlite3.Error):
            warn("تحقّق من المسار والصلاحيات / Check file and cache permissions")
        except Exception:
            warn(
                "تعذّر تنفيذ الأمر، راجع الخيارات عبر --help / Command failed, check options with --help"
            )
        raise SystemExit(2)


app = typer.Typer(cls=SafeGroup, no_args_is_help=True, pretty_exceptions_enable=False)
config = typer.Typer()
app.add_typer(config, name="config", help="الإعدادات / Settings")


@app.callback()
def main() -> None:
    """مُذاكِر • Local study tools for Arabic documents."""


@config.command("set")
def configure(key: str, value: str) -> None:
    """تعيين خيار / Set a non-secret TOML option."""
    set_option(key, value)
    typer.echo("حُفظ الإعداد / Setting saved")


@app.command()
def doctor() -> None:
    """تشخيص التثبيت / Check local services and dependencies."""
    table = Table("الأداة / Tool", "الحالة / Status", "الحل / Fix")
    for tool, ok, fix in diagnostics(load()):
        table.add_row(tool, "✓" if ok else "غير متاح / Missing", "" if ok else fix)
    Console(markup=False).print(table)


@app.command("summarize", help="تلخيص / Summarize with --style short, medium or detailed.")
@app.command("flashcards", help="بطاقات / Generate flashcards with --count.")
@app.command("quiz", help="اختبار / Generate a quiz with --difficulty easy, medium or hard.")
@app.command("glossary", help="مصطلحات / Extract definitions from text.")
@app.command("export", help="تصدير جميع المهام / Export study materials.")
def run(
    ctx: typer.Context,
    file: Path,
    style: str = "medium",
    count: int = 10,
    difficulty: str = "medium",
    fmt: Annotated[str, typer.Option("--format", help="md, json, anki, csv, pdf, docx")] = "md",
    out: Annotated[Path | None, typer.Option(help="مجلد الإخراج / Output directory")] = None,
    lang: str | None = None,
    provider: str | None = None,
    model: str | None = None,
    base_url: str | None = None,
    allow_remote: Annotated[
        bool | None, typer.Option(help="السماح بإرسال المادة / Send text outside this device")
    ] = None,
    offline: Annotated[
        bool, typer.Option("--offline", help="استخراج دون نموذج / Extract locally without a model")
    ] = False,
    cache: bool | None = None,
    chunk_size: int | None = None,
    overlap: int | None = None,
    max_mb: int | None = None,
    ocr: bool | None = None,
    whisper_model: str | None = None,
    keep_digits: bool | None = None,
    keep_marks: bool | None = None,
) -> None:
    cfg = load(
        lang=lang,
        provider=provider,
        model=model,
        base_url=base_url,
        allow_remote=allow_remote,
        cache=cache,
        chunk_size=chunk_size,
        overlap=overlap,
        max_mb=max_mb,
        keep_digits=keep_digits,
        ocr=ocr,
        whisper_model=whisper_model,
        keep_marks=keep_marks,
    )
    task = {"summarize": "summary", "export": "all"}.get(ctx.info_name or "", ctx.info_name or "")
    if fmt not in ("md", "json", "anki", "csv", "docx", "pdf") or (
        task in ("summary", "glossary") and fmt in ("anki", "csv")
    ):
        raise StudyError("تنسيق غير مناسب للمهمة / Invalid format for task")
    if task == "all" and fmt in ("anki", "csv"):
        task = "flashcards"
    doc = study(
        file, cfg, task, style=style, count=count, difficulty=difficulty, warn=warn, offline=offline
    )
    if fmt in ("docx", "pdf"):
        out = out or Path("out")
    result = "" if fmt in ("docx", "pdf") else render(doc, fmt)
    if out:
        out.mkdir(parents=True, exist_ok=True)
        dest = out / f"{file.stem}.{ctx.info_name}.{'csv' if fmt == 'anki' else fmt}"
        if dest.is_symlink() or dest.resolve() == file.resolve():
            raise StudyError("وجهة غير صالحة / Invalid output path")
        if fmt in ("docx", "pdf"):
            dest.write_bytes(document(doc, fmt))
        else:
            dest.write_text(result, encoding="utf-8", newline="")
        typer.echo(str(dest))
    else:
        sys.stdout.write(result)


@app.command()
def web(port: int = 8765) -> None:
    """واجهة عربية محلية / Start the local web UI."""
    from .server import serve

    serve(port)


if __name__ == "__main__":
    app()
