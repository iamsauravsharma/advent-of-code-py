"""`download` command to download puzzle input"""

from typing import Annotated

import typer

from ..config_file import get_all_session
from ..server_action import download_input
from ..utils import days_in_year, get_current_year, get_day
from .common import Days, Sessions, Years, day_option, session_option, year_option


def download(
    years: Annotated[
        Years, year_option("Year to download [default: latest year of problem]")
    ] = None,
    days: Annotated[
        Days, day_option("Day to download [default: latest unlocked day of a year]")
    ] = None,
    sessions: Annotated[
        Sessions, session_option("Session to download for [default: all session]")
    ] = None,
):
    """Download puzzle input from advent-of-code server"""
    years = years or [get_current_year()]
    sessions = sessions or get_all_session()
    for year in years:
        for day in days or [get_day(year)]:
            if day > days_in_year(year):
                raise typer.BadParameter(
                    f"{year} only has {days_in_year(year)} days", param_hint="--day"
                )
            for session in sessions:
                download_input(year, day, session)
