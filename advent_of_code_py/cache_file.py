"""Module which performs cache file related operation stored over CACHE_DIR of OS"""

import json
import time
from enum import Enum
from pathlib import Path
from typing import Any

from platformdirs import user_cache_dir

CACHE_APP_NAME = "advent-of-code"
SUBMISSION_COOLDOWN_SECONDS = 60.0

# keys of submission file
# {"last_submission_time": <unix time>, "answers": {<part>: {<answer>: <message>}}}
LAST_SUBMISSION_TIME_KEY = "last_submission_time"
ANSWERS_KEY = "answers"


class FileType(Enum):
    INPUT_FILE = "input.txt"
    SUBMISSION_FILE = "submission.json"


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
    data = _read_submission_data(year, day, session)
    data.setdefault(ANSWERS_KEY, {}).setdefault(str(part), {})[answer] = message
    _write_submission_data(year, day, session, data)


def last_submitted_answer_message(
    year: int, day: int, part: int, session: str, output: str
) -> str:
    """
    Check if answer is already submitted by user if submitted return message of last
    submission otherwise return an empty string
    """
    data = _read_submission_data(year, day, session)
    return data.get(ANSWERS_KEY, {}).get(str(part), {}).get(output, "")


def save_last_submission_time(year: int, day: int, session: str):
    """Save a time where a request is performed for last submission"""
    data = _read_submission_data(year, day, session)
    data[LAST_SUBMISSION_TIME_KEY] = time.time()
    _write_submission_data(year, day, session, data)


def check_less_than_one_min_submission(year: int, day: int, session: str) -> bool:
    """
    Check last submission time for solution return true if time is less than
    submission cooldown
    """
    last_time = _read_submission_data(year, day, session).get(LAST_SUBMISSION_TIME_KEY)
    if not isinstance(last_time, int | float):
        return False
    return time.time() - last_time < SUBMISSION_COOLDOWN_SECONDS


def session_cache_path(session: str) -> Path:
    """Return cache folder of a session"""
    return Path(user_cache_dir(appname=CACHE_APP_NAME)) / str(session)


def cache_file_path(year: int, day: int, session: str, file_type: FileType) -> Path:
    """Return desire path for a cache folders or files"""
    return session_cache_path(session) / str(year) / str(day) / file_type.value


def _read_submission_data(year: int, day: int, session: str) -> dict[str, Any]:
    submission_file = cache_file_path(year, day, session, FileType.SUBMISSION_FILE)
    if not submission_file.exists():
        return {}
    try:
        data = json.loads(submission_file.read_text())
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _write_submission_data(year: int, day: int, session: str, data: dict[str, Any]):
    submission_file = cache_file_path(year, day, session, FileType.SUBMISSION_FILE)
    _write(submission_file, json.dumps(data, indent=4, sort_keys=True))


def _write(path: Path, data: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data)
