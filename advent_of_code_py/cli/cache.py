"""`cache` commands to manage cached input and submission history"""

from typing import Annotated

import typer

from ..cache_file import cache_root, cached_day_paths, clear_cache
from .common import (
    Days,
    Sessions,
    Years,
    day_option,
    session_option,
    year_option,
)

app = typer.Typer(help="Perform action related to cache folder", no_args_is_help=True)


@app.command(help="Print location of cache folder")
def path():
    typer.echo(cache_root())


@app.command(
    help=(
        "Delete cached input and submission history. Defaults to every year, day and "
        "session present in cache folder"
    ),
)
def clear(
    years: Annotated[Years, year_option("Year to clear")] = None,
    days: Annotated[Days, day_option("Day to clear")] = None,
    sessions: Annotated[
        Sessions,
        session_option(
            "Session to clear, including sessions no longer present in config"
        ),
    ] = None,
    yes: Annotated[
        bool, typer.Option("--yes", help="Do not ask for confirmation")
    ] = False,
):
    day_paths = cached_day_paths(
        sessions=tuple(sessions or ()), years=tuple(years or ()), days=tuple(days or ())
    )
    if not day_paths:
        typer.echo("Nothing to clear")
        return
    root = cache_root()
    for day_path in day_paths:
        typer.echo(f"  {day_path.relative_to(root)}")
    # submission history prevents submitting already known wrong answer again
    if not yes:
        typer.confirm(
            f"Delete cache of {len(day_paths)} day(s) including submission history?",
            abort=True,
        )
    clear_cache(day_paths)
    typer.echo(f"Cleared cache of {len(day_paths)} day(s)")
