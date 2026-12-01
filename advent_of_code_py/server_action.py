"""module which performs server related actions such as submitting and downloading"""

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

INPUT_URL = "https://adventofcode.com/{}/day/{}/input"
SUBMIT_URL = "https://adventofcode.com/{}/day/{}/answer"
HEADERS = {"User-Agent": "github.com/iamsauravsharma/advent-of-code-py"}
TIMEOUT_SECONDS = 30

CORRECT_ANSWER_MESSAGE = "Congratulation, you have solved question correctly"
WAIT_MESSAGE = "You have to wait for 1 min before submitting next solution"


class InputDownloadError(Exception):
    """Raised when input cannot be downloaded from advent of code server"""


def download_input(year: int, day: int, session: str):
    """Download file from a advent of code server and save it for future reference"""
    if input_data_is_downloaded(year, day, session):
        return
    session_value = get_session_value(session)
    response = requests.get(
        INPUT_URL.format(year, day),
        cookies={"session": session_value},
        headers=HEADERS,
        timeout=TIMEOUT_SECONDS,
    )
    if response.status_code != 200:
        raise InputDownloadError(
            f"Failed to download input of {year} day {day} for session {session} "
            f"(status code {response.status_code}): {response.text.strip()}"
        )
    save_input_to_cache(year, day, session, response.text)


def submit_output(year: int, day: int, part: int, session: str, output: str) -> str:
    """Submit solution output to a advent of code server"""
    submitted_message = last_submitted_answer_message(year, day, part, session, output)
    if submitted_message:
        return submitted_message
    if check_less_than_one_min_submission(year, day, session):
        return WAIT_MESSAGE
    session_value = get_session_value(session)
    save_last_submission_time(year, day, session)
    response = requests.post(
        SUBMIT_URL.format(year, day),
        data={"level": part, "answer": output},
        cookies={"session": session_value},
        headers=HEADERS,
        timeout=TIMEOUT_SECONDS,
    )
    if response.status_code != 200:
        return (
            "Error submitting solution online. "
            f"Returned {response.status_code} status code"
        )
    text_data = response.text
    if "That's the right answer" in text_data:
        save_submitted_answer(year, day, part, session, output, CORRECT_ANSWER_MESSAGE)
        return CORRECT_ANSWER_MESSAGE
    if "too high" in text_data:
        message = "Your answer is too high"
    elif "too low" in text_data:
        message = "Your answer is too low"
    elif "That's not" in text_data:
        message = "That's not the right answer"
    elif "You don't seem" in text_data:
        return "You don't seem to be solving right level"
    elif "You gave an answer" in text_data:
        return WAIT_MESSAGE
    else:
        return "Got unknown message. Please retry if answered is not submitted"
    save_submitted_answer(year, day, part, session, output, message)
    return message
