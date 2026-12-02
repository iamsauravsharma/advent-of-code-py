"""`config` commands to manage sessions"""

import time
from typing import Annotated, Any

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
    get_check_result,
    get_session_value,
    mask_session_value,
    rename_in_json,
    save_check_result,
)
from .common import JsonOption, SessionName, fail, print_json, session_user

app = typer.Typer(help="Perform action related to config file", no_args_is_help=True)

# session cookies expire after about a month so suggest checking older results
CHECK_MAX_AGE_SECONDS = 30 * 24 * 60 * 60
NOT_CHECKED_MESSAGE = "unknown, run `aocpy config check`"


def _check(name: str, session_value: str) -> tuple[bool | None, str]:
    """
    Check session with advent of code server and save result in config. Result is
    not saved when session could not be checked
    """
    valid, user = session_user(session_value)
    if valid is not None:
        save_check_result(name, valid, user if valid else None)
    return valid, user


def _user_json(valid: bool | None, user: str | None) -> dict[str, Any]:
    """JSON fields of session user. user is reason when session is not valid"""
    return {
        "valid": valid,
        "user": user if valid else None,
        "error": None if valid else user,
    }


@app.command(help="Add session to config and check it with advent-of-code server")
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
    # session is saved even if it can not be checked, e.g. when offline
    valid, user = _check(name, session_value)
    if valid:
        typer.echo(f"Added session {name!r} (logged in as {user})")
    else:
        typer.echo(f"Added session {name!r}")
        typer.echo(f"Warning: session {name!r} is {user}", err=True)


@app.command(
    "list",
    help=(
        "List all session with masked value and user name saved by last "
        "`config add` or `config check`. Does not make any request"
    ),
)
def list_sessions(as_json: JsonOption = False):
    names = get_all_session()
    width = max((len(name) for name in names), default=0)
    json_output = []
    for name in names:
        value = mask_session_value(get_session_value(name))
        result = get_check_result(name)
        if result is None:
            valid, user, checked_at = None, NOT_CHECKED_MESSAGE, None
        else:
            valid, checked_at = result["valid"], result["checked_at"]
            user = result["user"] if valid else "invalid or expired"
        if as_json:
            json_output.append(
                {"name": name, "value": value}
                | _user_json(valid, user)
                | {"checked_at": checked_at}
            )
            continue
        if checked_at is not None and time.time() - checked_at > CHECK_MAX_AGE_SECONDS:
            user = f"{user}, checked long ago, run `aocpy config check`"
        typer.echo(f"{name:<{width}} = {value} ({user})")
    if as_json:
        print_json(json_output)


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
    help=(
        "Check whether session value is valid and save user name. Checks all "
        "sessions by default"
    )
)
def check(
    names: Annotated[
        list[str] | None,
        typer.Argument(metavar="NAME", help="Session names to check"),
    ] = None,
    as_json: JsonOption = False,
):
    names = names or get_all_session()
    if not names:
        fail(NO_SESSION_MESSAGE)
    all_valid = True
    json_output = []
    for name in names:
        try:
            session_value = get_session_value(name)
        except SessionNotFoundError as err:
            raise typer.BadParameter(str(err), param_hint="NAME") from err
        valid, user = _check(name, session_value)
        all_valid = all_valid and bool(valid)
        if as_json:
            json_output.append({"name": name} | _user_json(valid, user))
        else:
            typer.echo(
                f"{name}: valid (logged in as {user})" if valid else f"{name}: {user}"
            )
    if as_json:
        print_json(json_output)
    if not all_valid:
        raise typer.Exit(1)
