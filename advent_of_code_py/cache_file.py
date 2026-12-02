"""Module which performs cache file related operation stored over CACHE_DIR of OS"""

import json
import shutil
import time
from enum import Enum
from pathlib import Path
from typing import Any

from platformdirs import user_cache_dir

CACHE_APP_NAME = "advent-of-code"
SUBMISSION_COOLDOWN_SECONDS = 60.0

# keys of submission file
# {
#     "last_submission_time": <unix time>,
#     "parts": {
#         <part>: {
#             "correct_answer": <answer or missing>,
#             "submissions": [{"answer": ..., "message": ..., "time": <unix time>}]
#         }
#     }
# }
LAST_SUBMISSION_TIME_KEY = "last_submission_time"
PARTS_KEY = "parts"
CORRECT_ANSWER_KEY = "correct_answer"
SUBMISSIONS_KEY = "submissions"


class FileType(Enum):
    INPUT_FILE = "input.txt"
    SUBMISSION_FILE = "submission.json"


def input_data_is_downloaded(year: int, day: int, session: str) -> bool:
    """Check if an input is downloaded and cached"""
    return cache_file_path(year, day, session, FileType.INPUT_FILE).exists()


def save_input_to_cache(year: int, day: int, session: str, input_data: str):
    """Save a input to its cache location for future reference and use"""
    _write(cache_file_path(year, day, session, FileType.INPUT_FILE), input_data)


def get_cache_file_data(year: int, day: int, session: str) -> str:
    """Return cache file input data from cache folder for certain problem"""
    # imported lazily to avoid a circular import with server_action
    from .server_action import download_input

    download_input(year, day, session)
    return cache_file_path(year, day, session, FileType.INPUT_FILE).read_text()


def save_submitted_answer(
    year: int,
    day: int,
    part: int,
    session: str,
    answer: str,
    message: str,
    correct: bool = False,
):
    """
    Add submitted answer and its result message to submission history of a part.
    Correct answer is also saved as correct answer of the part
    """
    data = _read_submission_data(year, day, session)
    part_data = _part_data(data, part)
    part_data.setdefault(SUBMISSIONS_KEY, []).append(
        {"answer": answer, "message": message, "time": time.time()}
    )
    if correct:
        part_data[CORRECT_ANSWER_KEY] = answer
    _write_submission_data(year, day, session, data)


def save_correct_answer(year: int, day: int, part: int, session: str, answer: str):
    """
    Save correct answer of a part without adding a submission, e.g. when answer is
    known from puzzle page
    """
    data = _read_submission_data(year, day, session)
    _part_data(data, part)[CORRECT_ANSWER_KEY] = answer
    _write_submission_data(year, day, session, data)


def correct_answer(year: int, day: int, part: int, session: str) -> str | None:
    """Return correct answer of a part if it is known"""
    part_data = _read_submission_data(year, day, session).get(PARTS_KEY, {})
    return part_data.get(str(part), {}).get(CORRECT_ANSWER_KEY)


def submissions(year: int, day: int, part: int, session: str) -> list[dict[str, Any]]:
    """Return submission history of a part in order of submission"""
    part_data = _read_submission_data(year, day, session).get(PARTS_KEY, {})
    return list(part_data.get(str(part), {}).get(SUBMISSIONS_KEY, []))


def last_submitted_answer_message(
    year: int, day: int, part: int, session: str, output: str
) -> str:
    """
    Check if answer is already submitted by user if submitted return message of last
    submission of that answer otherwise return an empty string
    """
    for submission in reversed(submissions(year, day, part, session)):
        if submission.get("answer") == output:
            return submission.get("message", "")
    return ""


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


def cache_root() -> Path:
    """Return cache folder of advent-of-code-py"""
    return Path(user_cache_dir(appname=CACHE_APP_NAME))


def session_cache_path(session: str) -> Path:
    """Return cache folder of a session"""
    return cache_root() / str(session)


def cached_day_paths(
    sessions: tuple[str, ...] = (),
    years: tuple[int, ...] = (),
    days: tuple[int, ...] = (),
) -> list[Path]:
    """
    Return cache folders of days (<session>/<year>/<day>) present on disk. Empty
    filter matches everything. Sessions not present in config are also returned
    """
    root = cache_root()
    if not root.is_dir():
        return []
    matched = []
    for day_path in sorted(root.glob("*/*/*")):
        if not day_path.is_dir():
            continue
        session, year, day = day_path.relative_to(root).parts
        if not (year.isdigit() and day.isdigit()):
            continue
        if sessions and session not in sessions:
            continue
        if years and int(year) not in years:
            continue
        if days and int(day) not in days:
            continue
        matched.append(day_path)
    return sorted(
        matched,
        key=lambda path: (
            path.parent.parent.name,
            int(path.parent.name),
            int(path.name),
        ),
    )


def clear_cache(day_paths: list[Path]):
    """
    Delete cache folders of days including input and submission history. Session
    and year folders which become empty are also removed
    """
    root = cache_root()
    for day_path in day_paths:
        shutil.rmtree(day_path, ignore_errors=True)
        for parent in (day_path.parent, day_path.parent.parent):
            if parent != root and parent.is_dir() and not any(parent.iterdir()):
                parent.rmdir()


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


def _part_data(data: dict[str, Any], part: int) -> dict[str, Any]:
    return data.setdefault(PARTS_KEY, {}).setdefault(str(part), {})


def _write_submission_data(year: int, day: int, session: str, data: dict[str, Any]):
    submission_file = cache_file_path(year, day, session, FileType.SUBMISSION_FILE)
    _write(submission_file, json.dumps(data, indent=4, sort_keys=True))


def _write(path: Path, data: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data)
