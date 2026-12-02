"""`config` commands to manage sessions"""

from typing import Annotated

import typer

from ..cache_file import session_cache_path
from ..config_file import (
    NO_SESSION_MESSAGE,
    ReservedSessionNameError,
    SessionExistsError,
    SessionNotFoundError,
    add_to_json,
    delete_from_json,
    get_all_session,
    get_session_value,
    mask_session_value,
    rename_in_json,
)
from .common import SessionName, fail, session_user

app = typer.Typer(help="Perform action related to config file", no_args_is_help=True)


@app.command(help="Add session to config")
def add(
    name: SessionName,
    session_value: Annotated[
        str, typer.Argument(metavar="SESSION_VALUE", help="Session cookie value")
    ],
):
    try:
        add_to_json(**{name: session_value})
    except ReservedSessionNameError as err:
        raise typer.BadParameter(str(err), param_hint="NAME") from err


@app.command(
    "list",
    help="List all session with masked value and user name from advent-of-code server",
)
def list_sessions():
    names = get_all_session()
    width = max((len(name) for name in names), default=0)
    for name in names:
        value = get_session_value(name)
        _, user = session_user(value)
        typer.echo(f"{name:<{width}} = {mask_session_value(value)} ({user})")


@app.command(help="Remove session from config")
def remove(name: SessionName):
    delete_from_json(name)


@app.command(help="Rename session in config and move its cache folder")
def rename(
    old: Annotated[str, typer.Argument(metavar="OLD", help="Current session name")],
    new: Annotated[str, typer.Argument(metavar="NEW", help="New session name")],
):
    old_cache = session_cache_path(old)
    new_cache = session_cache_path(new)
    # check before changing config so config and cache are never out of sync
    if old_cache.exists() and new_cache.exists():
        fail(
            f"Cache folder of {new!r} already exists at {new_cache}. "
            "Remove it before renaming"
        )
    try:
        rename_in_json(old, new)
    except SessionNotFoundError as err:
        raise typer.BadParameter(str(err), param_hint="OLD") from err
    except (SessionExistsError, ReservedSessionNameError) as err:
        raise typer.BadParameter(str(err), param_hint="NEW") from err
    if old_cache.exists():
        new_cache.parent.mkdir(parents=True, exist_ok=True)
        old_cache.rename(new_cache)
    typer.echo(f"Renamed session {old!r} to {new!r}")


@app.command(
    help="Check whether session value is valid. Checks all sessions by default"
)
def check(
    names: Annotated[
        list[str] | None,
        typer.Argument(metavar="NAME", help="Session names to check"),
    ] = None,
):
    names = names or get_all_session()
    if not names:
        fail(NO_SESSION_MESSAGE)
    all_valid = True
    for name in names:
        try:
            session_value = get_session_value(name)
        except SessionNotFoundError as err:
            raise typer.BadParameter(str(err), param_hint="NAME") from err
        valid, user = session_user(session_value)
        all_valid = all_valid and valid
        typer.echo(
            f"{name}: valid (logged in as {user})" if valid else f"{name}: {user}"
        )
    if not all_valid:
        raise typer.Exit(1)
