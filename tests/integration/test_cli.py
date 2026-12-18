from typer.testing import CliRunner

from mudhakir.cli import app


def test_help():
    result = CliRunner().invoke(app, ["--help"])
    assert result.exit_code == 0 and "مُذاكِر" in result.stdout
