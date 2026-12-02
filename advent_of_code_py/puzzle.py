"""module used for defining puzzle decorator for submitting or solving problem"""

import functools
from collections.abc import Callable
from enum import Enum
from typing import Any

from .cache_file import get_cache_file_data
from .config_file import CUSTOM_INPUT_SESSION, SessionNotFoundError, get_all_session
from .server_action import CORRECT_ANSWER_MESSAGE, submit_output


class OperationType(Enum):
    SUBMIT = "submit"
    SOLVE = "solve"


class _Puzzle:
    """Puzzle class for handling a puzzle decorator"""

    def __init__(
        self,
        function: Callable[[str], Any],
        year: int,
        day: int,
        part: int,
        operation_type: OperationType,
        sessions: list[str] | None = None,
    ):
        """Initialize _Puzzle class"""
        functools.update_wrapper(self, function)
        self.function = function
        self.year = year
        self.day = day
        self.part = part
        self.operation_type = operation_type
        self._sessions = sessions

    @property
    def sessions(self) -> list[str]:
        """Sessions to run puzzle for. Defaults to all sessions present in config"""
        if self._sessions is None:
            return get_all_session()
        return self._sessions

    def __repr__(self):
        """Return repr value of class which is set to function __name__"""
        return self.function.__name__

    def get_function(self):
        """Get function from a class"""
        return self.function

    def __call__(self, input: str | None = None) -> dict[str, str]:
        """
        Run puzzle and return mapping of session to answer. Without input it runs for
        every session using their puzzle input. With custom input (e.g. example input)
        it runs once and only prints answer, it is never submitted. Result of None
        is skipped
        """
        if input is not None:
            # answer of custom input is not answer of puzzle so it is never submitted
            return self._run(CUSTOM_INPUT_SESSION, input, submit=False)
        sessions = self.sessions
        if not sessions:
            raise SessionNotFoundError(
                "No session configured. Add one with "
                "`advent-of-code-py config add <name> <value>`"
            )
        answers = {}
        for session in sessions:
            puzzle_input = get_cache_file_data(self.year, self.day, session)
            answers.update(
                self._run(
                    session,
                    puzzle_input,
                    submit=self.operation_type == OperationType.SUBMIT,
                )
            )
        return answers

    def _run(self, session: str, puzzle_input: str, submit: bool) -> dict[str, str]:
        result = self.function(puzzle_input)
        if result is None:
            return {}
        answer = str(result)
        prefix = f"{session}:{self.year}-{self.day}-{self.part}: {answer}"
        if submit:
            message = submit_output(self.year, self.day, self.part, session, answer)
            symbol = "✓" if message == CORRECT_ANSWER_MESSAGE else "❌"
            print(f"{prefix} {symbol} {message}")
        else:
            print(prefix)
        return {session: answer}


def submit(
    year: int,
    day: int,
    part: int,
    session_list: list[str] | None = None,
):
    """
    Puzzle decorator used to submit a solution to advent of code server and provide
    result. If input is not provided then it downloads input and cache it for
    submitting solution.
    """

    def _action(function):
        return _Puzzle(
            function=function,
            operation_type=OperationType.SUBMIT,
            year=year,
            day=day,
            part=part,
            sessions=session_list,
        )

    return _action


def solve(
    year: int,
    day: int,
    part: int,
    session_list: list[str] | None = None,
):
    """
    Puzzle decorator used to only solve a problem & print output value. It doesn't
    submit output to advent of code server to validate whether an answer is correct
    or not. By default it downloads input from advent-of-code server. Custom input
    can be provided by calling decorated function with input value.
    """

    def _action(function):
        return _Puzzle(
            function=function,
            operation_type=OperationType.SOLVE,
            year=year,
            day=day,
            part=part,
            sessions=session_list,
        )

    return _action
