"""Main CLI for advent-of-code helper tool"""

import typer

from . import cache, config
from .download import download
from .status import status

app = typer.Typer(
    help="CLI tool to perform action related to advent-of-code",
    no_args_is_help=True,
)
app.add_typer(config.app, name="config")
app.add_typer(cache.app, name="cache")
app.command()(download)
app.command()(status)


def main():
    """Entry point of advent-of-code-py CLI"""
    app()
