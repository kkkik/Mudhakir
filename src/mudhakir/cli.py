"""واجهة مُذاكِر."""

import typer

app = typer.Typer(no_args_is_help=True, pretty_exceptions_enable=False)


@app.callback()
def main() -> None:
    """مُذاكِر • Local study tools for Arabic documents."""
