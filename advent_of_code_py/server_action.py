"""module which performs server related actions such as submitting and downloading"""

import re
import time
from email.utils import getaddresses
from http import HTTPStatus
from importlib.metadata import metadata

import requests

from .cache_file import (
    check_less_than_one_min_submission,
    correct_answer,
    input_data_is_downloaded,
    last_submitted_answer_message,
    save_correct_answer,
    save_input_to_cache,
    save_last_submission_time,
    save_submitted_answer,
)
from .config_file import get_session_value

AOC_URL = "https://adventofcode.com"
YEAR_URL = AOC_URL + "/{}"
SETTINGS_URL = AOC_URL + "/settings"
PUZZLE_URL = YEAR_URL + "/day/{}"
INPUT_URL = PUZZLE_URL + "/input"
SUBMIT_URL = PUZZLE_URL + "/answer"
PROJECT_URL = "github.com/iamsauravsharma/advent-of-code-py"


def _user_agent() -> str:
    """
    Advent of code asks automated tools to put contact info of maintainer of the tool
    (not of person using it) in User-Agent along with link to the tool. See
    https://www.reddit.com/r/adventofcode/wiki/faqs/automation. Version and contact
    are read from package metadata (pyproject.toml) e.g.
    advent-of-code-py/0.6.0 (github.com/iamsauravsharma/advent-of-code-py by ...)
    """
    package_metadata = metadata("advent-of-code-py")
    contact_header = package_metadata.get("Maintainer-email") or package_metadata.get(
        "Author-email", ""
    )
    contacts = [address for _, address in getaddresses([contact_header]) if address]
    contact = f" by {', '.join(contacts)}" if contacts else ""
    return f"advent-of-code-py/{package_metadata['Version']} ({PROJECT_URL}{contact})"


USER_AGENT = _user_agent()
HEADERS = {"User-Agent": USER_AGENT}
TIMEOUT_SECONDS = 30
# GET requests are retried on transient errors with exponential backoff (1s, 2s).
# Submit is never retried as it is not safe to send same answer twice. 500 is not
# retried as advent of code returns it for invalid session
RETRY_ATTEMPTS = 3
RETRY_BACKOFF_SECONDS = 1.0
RETRY_STATUS_CODES = frozenset(
    {HTTPStatus.BAD_GATEWAY, HTTPStatus.SERVICE_UNAVAILABLE, HTTPStatus.GATEWAY_TIMEOUT}
)

# puzzle page lists answer of every solved part in order of part
SOLVED_ANSWER_PATTERN = re.compile(r"Your puzzle answer was <code>(.*?)</code>")
# year calendar page has a link for every unlocked day e.g. "Day 1, two stars"
CALENDAR_DAY_PATTERN = re.compile(r'aria-label="Day (\d+)(?:, (one|two) stars?)?"')
# re.findall returns empty string for a day without stars
CALENDAR_STARS = {"": 0, "one": 1, "two": 2}
# every page shows name of logged in user
USER_NAME_PATTERN = re.compile(r'<div class="user">([^<]*)')

# Messages shown for submission result
CORRECT_ANSWER_MESSAGE = "Congratulation, you have solved question correctly"
TOO_HIGH_MESSAGE = "Your answer is too high"
TOO_LOW_MESSAGE = "Your answer is too low"
WRONG_ANSWER_MESSAGE = "That's not the right answer"
ALREADY_SOLVED_MESSAGE = "Already solved with a different answer {}"
WAIT_MESSAGE = "You have to wait for 1 min before submitting next solution"
LOCKED_LEVEL_MESSAGE = "This part is locked. Solve previous part first"
UNKNOWN_RESPONSE_MESSAGE = (
    "Got unknown response. Please retry if answer is not submitted"
)

# text present in server response for a wrong answer and message saved for it.
# Checked in order as every wrong answer response contains "That's not"
WRONG_ANSWER_RESPONSES = (
    ("too high", TOO_HIGH_MESSAGE),
    ("too low", TOO_LOW_MESSAGE),
    ("That's not", WRONG_ANSWER_MESSAGE),
)


class InputDownloadError(Exception):
    """Raised when input cannot be downloaded from advent of code server"""


class StatusError(Exception):
    """Raised when status of a year cannot be fetched from advent of code server"""


def _get(url: str, session_value: str) -> requests.Response:
    """GET request which is retried on connection error, timeout and 502/503/504"""
    for attempt in range(RETRY_ATTEMPTS):
        last_attempt = attempt == RETRY_ATTEMPTS - 1
        try:
            response = requests.get(
                url,
                cookies={"session": session_value},
                headers=HEADERS,
                timeout=TIMEOUT_SECONDS,
            )
        except (requests.ConnectionError, requests.Timeout):
            if last_attempt:
                raise
        else:
            if last_attempt or response.status_code not in RETRY_STATUS_CODES:
                return response
        time.sleep(RETRY_BACKOFF_SECONDS * 2**attempt)
    raise AssertionError("unreachable")


def download_input(year: int, day: int, session: str):
    """Download file from a advent of code server and save it for future reference"""
    if input_data_is_downloaded(year, day, session):
        return
    response = _get(INPUT_URL.format(year, day), get_session_value(session))
    if response.status_code != HTTPStatus.OK:
        raise InputDownloadError(
            f"Failed to download input of {year} day {day} for session {session} "
            f"(status code {response.status_code}): {response.text.strip()}"
        )
    save_input_to_cache(year, day, session, response.text)


def solved_answers(year: int, day: int, session_value: str) -> list[str] | None:
    """
    Return answers of already solved parts from puzzle page in order of part.
    Return None if puzzle page cannot be fetched
    """
    try:
        response = _get(PUZZLE_URL.format(year, day), session_value)
    except requests.RequestException:
        return None
    if response.status_code != HTTPStatus.OK:
        return None
    return SOLVED_ANSWER_PATTERN.findall(response.text)


def _solved_message(solved_answer: str, output: str) -> str:
    if solved_answer == output:
        return CORRECT_ANSWER_MESSAGE
    return ALREADY_SOLVED_MESSAGE.format(solved_answer)


def submit_output(year: int, day: int, part: int, session: str, output: str) -> str:
    """Submit solution output to a advent of code server"""
    known_correct = correct_answer(year, day, part, session)
    if known_correct is not None:
        return _solved_message(known_correct, output)
    submitted_message = last_submitted_answer_message(year, day, part, session, output)
    if submitted_message:
        return submitted_message
    session_value = get_session_value(session)
    # check if part is already solved so answer is not submitted again when local
    # submission history is missing
    answers = solved_answers(year, day, session_value)
    if answers is not None and len(answers) >= part:
        solved_answer = answers[part - 1]
        save_correct_answer(year, day, part, session, solved_answer)
        return _solved_message(solved_answer, output)
    if check_less_than_one_min_submission(year, day, session):
        return WAIT_MESSAGE
    save_last_submission_time(year, day, session)
    response = requests.post(
        SUBMIT_URL.format(year, day),
        data={"level": part, "answer": output},
        cookies={"session": session_value},
        headers=HEADERS,
        timeout=TIMEOUT_SECONDS,
    )
    if response.status_code != HTTPStatus.OK:
        return (
            "Error submitting solution online. "
            f"Returned {response.status_code} status code"
        )
    text_data = response.text
    if "That's the right answer" in text_data:
        save_submitted_answer(
            year, day, part, session, output, CORRECT_ANSWER_MESSAGE, correct=True
        )
        return CORRECT_ANSWER_MESSAGE
    for response_text, message in WRONG_ANSWER_RESPONSES:
        if response_text in text_data:
            save_submitted_answer(year, day, part, session, output, message)
            return message
    if "You don't seem" in text_data:
        return LOCKED_LEVEL_MESSAGE
    if "You gave an answer" in text_data:
        return WAIT_MESSAGE
    return UNKNOWN_RESPONSE_MESSAGE


def logged_in_user(session_value: str) -> str | None:
    """
    Return name of user logged in with session value or None if session is invalid or
    expired. Network errors are raised as requests.RequestException
    """
    response = _get(SETTINGS_URL, session_value)
    if response.status_code != HTTPStatus.OK:
        return None
    match = USER_NAME_PATTERN.search(response.text)
    return match.group(1).strip() if match else ""


def year_stars(year: int, session_value: str) -> dict[int, int]:
    """
    Return stars (0, 1 or 2) of every unlocked day of a year from calendar page.
    Days which are not unlocked yet are not present
    """
    response = _get(YEAR_URL.format(year), session_value)
    if response.status_code != HTTPStatus.OK:
        raise StatusError(
            f"Failed to fetch status of {year} (status code {response.status_code})"
        )
    return {
        int(day): CALENDAR_STARS[stars]
        for day, stars in CALENDAR_DAY_PATTERN.findall(response.text)
    }
