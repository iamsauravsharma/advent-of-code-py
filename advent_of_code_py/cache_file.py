"""Module which performs cache file related operation stored over CACHE_DIR of OS"""

import time
from enum import Enum
from pathlib import Path

from platformdirs import user_cache_dir

SUBMISSION_COOLDOWN_SECONDS = 60.0


class FileType(Enum):
    INPUT_FILE = "input.txt"
    SUBMISSION_FILE = "submission.txt"
    TIME_FILE = "time.txt"


def input_data_is_downloaded(year: int, day: int, session: str) -> bool:
    """Check if an input is downloaded and cached"""
    return cache_file_path(year, day, session, FileType.INPUT_FILE).exists()


def save_input_to_cache(year: int, day: int, session: str, input_data: str):
    """Save a input to its cache location for future reference and use"""
    _write(cache_file_path(year, day, session, FileType.INPUT_FILE), input_data)


def delete_input(year: int, day: int, session: str):
    """Delete input from a cache folder"""
    cache_file_path(year, day, session, FileType.INPUT_FILE).unlink(missing_ok=True)


def get_cache_file_data(year: int, day: int, session: str) -> str:
    """Return cache file input data from cache folder for certain problem"""
    # imported lazily to avoid a circular import with server_action
    from .server_action import download_input

    download_input(year, day, session)
    return cache_file_path(year, day, session, FileType.INPUT_FILE).read_text()


def save_submitted_answer(
    year: int, day: int, part: int, session: str, answer: str, message: str
):
    """Save submitted answer and its result message to the submission file"""
    submitted_file = cache_file_path(year, day, session, FileType.SUBMISSION_FILE)
    submitted_file.parent.mkdir(parents=True, exist_ok=True)
    message = message.replace("\n", " ")
    with submitted_file.open("a") as opened_file:
        opened_file.write(f"{part}!{answer}:{message}\n")


def last_submitted_answer_message(
    year: int, day: int, part: int, session: str, output: str
) -> str:
    """
    Check if answer is already submitted by user if submitted return message of last
    submission otherwise return an empty string
    """
    submission_file = cache_file_path(year, day, session, FileType.SUBMISSION_FILE)
    if not submission_file.exists():
        return ""
    last_answer_message = ""
    for line in submission_file.read_text().splitlines():
        submitted_part, separator, rest = line.partition("!")
        if not separator or submitted_part != str(part):
            continue
        # stored messages never contain ":" so split from the right to allow
        # answers which contain ":"
        answer, separator, message = rest.rpartition(":")
        if separator and answer == output:
            last_answer_message = message
    return last_answer_message


def save_last_submission_time(year: int, day: int, session: str):
    """Save a time where a request is performed for last submission"""
    _write(cache_file_path(year, day, session, FileType.TIME_FILE), str(time.time()))


def check_less_than_one_min_submission(year: int, day: int, session: str) -> bool:
    """
    Check last submission time for solution return true if time is less than 60 second
    """
    last_time_file = cache_file_path(year, day, session, FileType.TIME_FILE)
    try:
        last_time = float(last_time_file.read_text())
    except (FileNotFoundError, ValueError):
        return False
    return time.time() - last_time < SUBMISSION_COOLDOWN_SECONDS


def cache_file_path(year: int, day: int, session: str, file_type: FileType) -> Path:
    """Return desire path for a cache folders or files"""
    cache_location = Path(user_cache_dir(appname="advent-of-code"))
    return cache_location / str(session) / str(year) / str(day) / file_type.value


def _write(path: Path, data: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data)
