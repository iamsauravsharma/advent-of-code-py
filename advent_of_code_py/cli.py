"""Main CLI for advent-of-code helper tool"""

import click
import requests

from .cache_file import (
    cache_root,
    cached_day_paths,
    clear_cache,
    session_cache_path,
)
from .config_file import (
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
from .server_action import StatusError, download_input, logged_in_user, year_stars
from .utils import (
    DAYS_PER_EVENT,
    FIRST_YEAR,
    days_in_year,
    get_current_year,
    get_day,
)


@click.group(help="CLI tool to perform action related to advent-of-code")
def main():
    pass


@main.group(help="perform action related to config file")
def config():
    pass


@config.command(help="add session to config")
@click.argument("name")
@click.argument("session_value")
def add(name: str, session_value: str):
    try:
        add_to_json(**{name: session_value})
    except ReservedSessionNameError as err:
        raise click.BadParameter(str(err), param_hint="NAME") from err


def _session_user(session_value: str) -> tuple[bool, str]:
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


@config.command(
    "list",
    help="list all session with masked value and user name from advent-of-code server",
)
def list_config_session():
    names = get_all_session()
    width = max((len(name) for name in names), default=0)
    for name in names:
        value = get_session_value(name)
        _, user = _session_user(value)
        click.echo(f"{name:<{width}} = {mask_session_value(value)} ({user})")


@config.command("remove", help="remove session from config")
@click.argument("name")
def remove_config_data(name: str):
    delete_from_json(name)


@config.command("rename", help="rename session in config and move its cache folder")
@click.argument("old")
@click.argument("new")
def rename_config_session(old: str, new: str):
    old_cache = session_cache_path(old)
    new_cache = session_cache_path(new)
    # check before changing config so config and cache are never out of sync
    if old_cache.exists() and new_cache.exists():
        raise click.ClickException(
            f"Cache folder of {new!r} already exists at {new_cache}. "
            "Remove it before renaming"
        )
    try:
        rename_in_json(old, new)
    except SessionNotFoundError as err:
        raise click.BadParameter(str(err), param_hint="OLD") from err
    except (SessionExistsError, ReservedSessionNameError) as err:
        raise click.BadParameter(str(err), param_hint="NEW") from err
    if old_cache.exists():
        new_cache.parent.mkdir(parents=True, exist_ok=True)
        old_cache.rename(new_cache)
    click.echo(f"Renamed session {old!r} to {new!r}")


@config.command(
    "check",
    help="check whether session value is valid. Checks all sessions by default",
)
@click.argument("names", metavar="[NAME]...", nargs=-1)
def check_config_session(names: tuple[str, ...]):
    names = names or tuple(get_all_session())
    if not names:
        raise click.ClickException(NO_SESSION_MESSAGE)
    all_valid = True
    for name in names:
        try:
            session_value = get_session_value(name)
        except SessionNotFoundError as err:
            raise click.BadParameter(str(err), param_hint="NAME") from err
        valid, user = _session_user(session_value)
        all_valid = all_valid and valid
        click.echo(
            f"{name}: valid (logged in as {user})" if valid else f"{name}: {user}"
        )
    if not all_valid:
        raise SystemExit(1)


@main.command(help="download solution from advent-of-code server")
@click.option(
    "--year",
    "-y",
    "years",
    type=click.IntRange(min=FIRST_YEAR),
    multiple=True,
    help="Pass input download year [default: latest year of problem]",
)
@click.option(
    "--day",
    "-d",
    "days",
    type=click.IntRange(1, DAYS_PER_EVENT),
    multiple=True,
    help="Pass input download day [default: latest unlocked day of a year]",
)
@click.option(
    "--session",
    "-s",
    "sessions",
    multiple=True,
    help="Pass session name or use all session as default",
)
def download(years: tuple[int, ...], days: tuple[int, ...], sessions: tuple[str, ...]):
    if not years:
        years = (get_current_year(),)
    if not sessions:
        sessions = tuple(get_all_session())
    for year in years:
        year_days = days or (get_day(year),)
        for day in year_days:
            if day > days_in_year(year):
                raise click.BadParameter(
                    f"{year} only has {days_in_year(year)} days", param_hint="--day"
                )
            for session in sessions:
                download_input(year, day, session)


@main.command(help="show stars of every day from advent-of-code server")
@click.option(
    "--year",
    "-y",
    "years",
    type=click.IntRange(min=FIRST_YEAR),
    multiple=True,
    help="Year to show status of [default: latest year of problem]",
)
@click.option(
    "--session",
    "-s",
    "sessions",
    multiple=True,
    help="Session to show status of [default: all session]",
)
def status(years: tuple[int, ...], sessions: tuple[str, ...]):
    years = years or (get_current_year(),)
    sessions = sessions or tuple(get_all_session())
    if not sessions:
        raise click.ClickException(NO_SESSION_MESSAGE)
    for session in sessions:
        try:
            session_value = get_session_value(session)
        except SessionNotFoundError as err:
            raise click.BadParameter(str(err), param_hint="--session") from err
        for year in years:
            try:
                stars = year_stars(year, session_value)
            except (StatusError, requests.RequestException) as err:
                raise click.ClickException(str(err)) from err
            total_days = days_in_year(year)
            click.echo(
                f"{session} {year}: {sum(stars.values())}/{total_days * 2} stars"
            )
            for day in range(1, total_days + 1):
                if day in stars:
                    day_stars = "\u2605" * stars[day] + "\u2606" * (2 - stars[day])
                else:
                    day_stars = "locked"
                click.echo(f"  day {day:>2}  {day_stars}")


@main.group(help="perform action related to cache folder")
def cache():
    pass


@cache.command("path", help="print location of cache folder")
def cache_path():
    click.echo(cache_root())


@cache.command(
    "clear",
    help=(
        "delete cached input and submission history. Defaults to every year, day and "
        "session present in cache folder"
    ),
)
@click.option(
    "--year",
    "-y",
    "years",
    type=click.IntRange(min=FIRST_YEAR),
    multiple=True,
    help="Year to clear",
)
@click.option(
    "--day",
    "-d",
    "days",
    type=click.IntRange(1, DAYS_PER_EVENT),
    multiple=True,
    help="Day to clear",
)
@click.option(
    "--session",
    "-s",
    "sessions",
    multiple=True,
    help="Session to clear, including sessions no longer present in config",
)
@click.option("--yes", is_flag=True, help="Do not ask for confirmation")
def cache_clear(
    years: tuple[int, ...], days: tuple[int, ...], sessions: tuple[str, ...], yes: bool
):
    day_paths = cached_day_paths(sessions=sessions, years=years, days=days)
    if not day_paths:
        click.echo("Nothing to clear")
        return
    root = cache_root()
    for day_path in day_paths:
        click.echo(f"  {day_path.relative_to(root)}")
    # submission history prevents submitting already known wrong answer again
    if not yes:
        click.confirm(
            f"Delete cache of {len(day_paths)} day(s) including submission history?",
            abort=True,
        )
    clear_cache(day_paths)
    click.echo(f"Cleared cache of {len(day_paths)} day(s)")
