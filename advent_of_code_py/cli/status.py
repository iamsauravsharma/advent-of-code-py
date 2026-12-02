"""`status` command to show stars of every day"""

from typing import Annotated

import requests
import typer

from ..config_file import (
    NO_SESSION_MESSAGE,
    SessionNotFoundError,
    get_all_session,
    get_session_value,
)
from ..server_action import StatusError, year_stars
from ..utils import days_in_year, get_current_year
from .common import (
    JsonOption,
    Sessions,
    Years,
    fail,
    print_json,
    session_option,
    year_option,
)


def status(
    years: Annotated[
        Years, year_option("Year to show status of [default: latest year of problem]")
    ] = None,
    sessions: Annotated[
        Sessions, session_option("Session to show status of [default: all session]")
    ] = None,
    as_json: JsonOption = False,
):
    """Show stars of every day from advent-of-code server"""
    years = years or [get_current_year()]
    sessions = sessions or get_all_session()
    if not sessions:
        fail(NO_SESSION_MESSAGE)
    json_output = []
    for session in sessions:
        try:
            session_value = get_session_value(session)
        except SessionNotFoundError as err:
            raise typer.BadParameter(str(err), param_hint="--session") from err
        for year in years:
            try:
                stars = year_stars(year, session_value)
            except (StatusError, requests.RequestException) as err:
                fail(str(err))
            total_days = days_in_year(year)
            if as_json:
                json_output.append(
                    {
                        "session": session,
                        "year": year,
                        "stars": sum(stars.values()),
                        "max_stars": total_days * 2,
                        # null for a day which is not unlocked yet
                        "days": {
                            str(day): stars.get(day) for day in range(1, total_days + 1)
                        },
                    }
                )
                continue
            typer.echo(
                f"{session} {year}: {sum(stars.values())}/{total_days * 2} stars"
            )
            for day in range(1, total_days + 1):
                if day in stars:
                    day_stars = "★" * stars[day] + "☆" * (2 - stars[day])
                else:
                    day_stars = "locked"
                typer.echo(f"  day {day:>2}  {day_stars}")
    if as_json:
        print_json(json_output)
