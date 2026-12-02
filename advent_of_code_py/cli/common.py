"""Options and helpers shared by commands of advent-of-code-py CLI"""

from typing import Annotated, NoReturn

import requests
import typer

from ..server_action import logged_in_user
from ..utils import DAYS_PER_EVENT, FIRST_YEAR


def year_option(help: str):
    """Repeatable --year/-y option"""
    return typer.Option("--year", "-y", min=FIRST_YEAR, help=help)


def day_option(help: str):
    """Repeatable --day/-d option"""
    return typer.Option("--day", "-d", min=1, max=DAYS_PER_EVENT, help=help)


def session_option(help: str):
    """Repeatable --session/-s option"""
    return typer.Option("--session", "-s", help=help)


Years = list[int] | None
Days = list[int] | None
Sessions = list[str] | None

# arguments used by multiple commands
SessionName = Annotated[str, typer.Argument(metavar="NAME", help="Session name")]


def fail(message: str) -> NoReturn:
    """Print error message and exit with code 1"""
    typer.echo(f"Error: {message}", err=True)
    raise typer.Exit(1)


def session_user(session_value: str) -> tuple[bool, str]:
    """
    Return whether session is valid and text describing user of session. Makes a
    request to advent of code server
    """
    try:
        user = logged_in_user(session_value)
    except requests.RequestException as err:
        return False, f"could not check ({err.__class__.__name__})"
    if user is None:
        return False, "invalid or expired"
    return True, user or "unknown user"
