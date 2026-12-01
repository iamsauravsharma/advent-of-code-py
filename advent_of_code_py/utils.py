"""utility module used to find latest year and day for advent of code problems"""

import datetime

FIRST_YEAR = 2015
DAYS_PER_EVENT = 25
# number of puzzle days was reduced to 12 starting from 2025
SHORT_EVENT_START_YEAR = 2025
DAYS_PER_SHORT_EVENT = 12
# advent of code puzzles unlock at midnight EST (UTC-5) irrespective of DST
AOC_TIMEZONE = datetime.timezone(datetime.timedelta(hours=-5), "EST")


def _now() -> datetime.datetime:
    return datetime.datetime.now(tz=AOC_TIMEZONE)


def days_in_year(year: int) -> int:
    """Return number of puzzle days for a year"""
    if year >= SHORT_EVENT_START_YEAR:
        return DAYS_PER_SHORT_EVENT
    return DAYS_PER_EVENT


def get_current_year() -> int:
    """
    Get latest year of advent of code return old year if month is not December
    otherwise return current year
    """
    date_time = _now()
    if date_time.month < 12:
        return date_time.year - 1
    return date_time.year


def get_day(year: int | None = None) -> int:
    """
    Get latest unlocked day of a year. Return last day of year if it is not December
    of that year
    """
    date_time = _now()
    if year is None:
        year = get_current_year()
    last_day = days_in_year(year)
    if date_time.year == year and date_time.month == 12:
        return min(date_time.day, last_day)
    return last_day
