import json

from typer.testing import CliRunner

from mudhakir.cli import app
from mudhakir.llm.mock import MockProvider


def test_help():
    result = CliRunner().invoke(app, ["--help"])
    assert result.exit_code == 0 and "مُذاكِر" in result.stdout


def test_commands(tmp_path, monkeypatch):
    cli = CliRunner()
    file = tmp_path / "موضوع.md"
    file.write_text("العبارة هي نص قصير.")
    fake = MockProvider(
        '{"points":["نص قصير"]}',
        '{"items":[{"question":"التعريف","answer":"نص قصير"}]}',
        '{"items":[{"question":"تعريف العبارة","choices":["نص قصير","رقم","جدول","رمز"],"correct":0,"explanation":"حسب الدرس"}]}',
    )
    monkeypatch.setattr("mudhakir.tasks.run.provider", lambda *_: fake)
    assert cli.invoke(app, ["config", "set", "provider", "ollama"]).exit_code == 0
    for task, fmt in [("summarize", "json"), ("flashcards", "anki"), ("quiz", "md")]:
        result = cli.invoke(app, [task, str(file), "--format", fmt, "--count", "1"])
        assert result.exit_code == 0 and "نص قصير" in result.stdout
        if fmt == "json":
            assert json.loads(result.stdout)["summary"]
    result = cli.invoke(app, ["export", str(file), "--count", "1", "--out", str(tmp_path)])
    assert result.exit_code == 0 and (tmp_path / "موضوع.export.md").exists()
    assert len(fake.calls) == 3


def test_errors():
    for args in [
        ["config", "set", "api_key", "dummy_value_482"],
        ["quiz", "missing.pdf"],
        ["export"],
        ["invalid"],
    ]:
        result = CliRunner().invoke(app, args)
        assert (
            result.exit_code != 0
            and "dummy_value_482" not in result.output
            and "/" in result.output
        )


def test_arabic_filenames_with_spaces(tmp_path):
    file = tmp_path / "الوحدة الأولى.txt"
    file.write_text("التبخر هو تحوّل الماء إلى بخار.")
    folder = tmp_path / "نتائج المذاكرة"
    result = CliRunner().invoke(app, ["summarize", str(file), "--out", str(folder), "--offline"])
    assert result.exit_code == 0
    assert "التبخر" in (folder / "الوحدة الأولى.summarize.md").read_text()
