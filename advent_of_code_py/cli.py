"""Main CLI for advent-of-code helper tool"""

import click

from .cache_file import delete_input
from .config_file import (
    ReservedSessionNameError,
    add_to_json,
    delete_from_json,
    get_all_session,
    print_all_session,
)
from .server_action import download_input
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


@config.command("list", help="list all session present in config with masked value")
def list_config_session():
    print_all_session()


@config.command("remove", help="remove session from config")
@click.argument("name")
def remove_config_data(name: str):
    delete_from_json(name)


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


@main.command("remove", help="delete a input file from cache folder")
@click.option(
    "--year",
    "-y",
    "years",
    type=click.IntRange(min=FIRST_YEAR),
    multiple=True,
    help="Year from which input is to be delete default all",
)
@click.option(
    "--day",
    "-d",
    "days",
    type=click.IntRange(1, DAYS_PER_EVENT),
    multiple=True,
    help="Day from which input file is to be delete default all day",
)
@click.option(
    "--session",
    "-s",
    "sessions",
    multiple=True,
    help="Session from which input file is to be deleted default all session",
)
def remove_cache(
    years: tuple[int, ...], days: tuple[int, ...], sessions: tuple[str, ...]
):
    if not years:
        years = tuple(range(FIRST_YEAR, get_current_year() + 1))
    if not sessions:
        sessions = tuple(get_all_session())
    for year in years:
        for day in days or range(1, days_in_year(year) + 1):
            for session in sessions:
                delete_input(year, day, session)
