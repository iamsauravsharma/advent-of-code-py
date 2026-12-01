"""module which performs server related actions such as submitting and downloading"""

import re
from http import HTTPStatus

import requests

from .cache_file import (
    check_less_than_one_min_submission,
    input_data_is_downloaded,
    last_submitted_answer_message,
    save_input_to_cache,
    save_last_submission_time,
    save_submitted_answer,
)
from .config_file import get_session_value

PUZZLE_URL = "https://adventofcode.com/{}/day/{}"
INPUT_URL = PUZZLE_URL + "/input"
SUBMIT_URL = PUZZLE_URL + "/answer"
HEADERS = {"User-Agent": "github.com/iamsauravsharma/advent-of-code-py"}
TIMEOUT_SECONDS = 30

# puzzle page lists answer of every solved part in order of part
SOLVED_ANSWER_PATTERN = re.compile(r"Your puzzle answer was <code>(.*?)</code>")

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


def _get(url: str, session_value: str) -> requests.Response:
    return requests.get(
        url,
        cookies={"session": session_value},
        headers=HEADERS,
        timeout=TIMEOUT_SECONDS,
    )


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


def submit_output(year: int, day: int, part: int, session: str, output: str) -> str:
    """Submit solution output to a advent of code server"""
    submitted_message = last_submitted_answer_message(year, day, part, session, output)
    if submitted_message:
        return submitted_message
    session_value = get_session_value(session)
    # check if part is already solved so answer is not submitted again when local
    # submission history is missing
    answers = solved_answers(year, day, session_value)
    if answers is not None and len(answers) >= part:
        solved_answer = answers[part - 1]
        if solved_answer == output:
            message = CORRECT_ANSWER_MESSAGE
        else:
            message = ALREADY_SOLVED_MESSAGE.format(solved_answer)
        save_submitted_answer(year, day, part, session, output, message)
        return message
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
        save_submitted_answer(year, day, part, session, output, CORRECT_ANSWER_MESSAGE)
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
