"""module used for defining puzzle decorator for submitting or solving problem"""

import contextlib
import functools
import time
from collections.abc import Callable, Iterable, Iterator
from contextvars import ContextVar
from dataclasses import dataclass
from enum import Enum
from typing import Any

from .cache_file import get_cache_file_data
from .config_file import (
    CUSTOM_INPUT_SESSION,
    NO_SESSION_MESSAGE,
    SessionNotFoundError,
    get_all_session,
)
from .server_action import CORRECT_ANSWER_MESSAGE, submit_output


@dataclass(frozen=True, kw_only=True)
class PuzzleResult:
    """Result of running a puzzle function for a session"""

    session: str
    year: int
    day: int
    part: int
    answer: str
    # seconds spent in solution function only, excluding input download and submit
    duration: float
    # True or False when answer is submitted, None when answer is not checked (solve,
    # custom input or submit disabled)
    correct: bool | None = None
    # message of submission result, None when answer is not submitted
    message: str | None = None

    def __str__(self) -> str:
        return self.answer


def format_result(result: PuzzleResult) -> str:
    """Format result as a line e.g. default:2026-1-1: 42 ✓ <message>"""
    line = f"{result.session}:{result.year}-{result.day}-{result.part}: {result.answer}"
    if result.message is None:
        return line
    return f"{line} {'✓' if result.correct else '❌'} {result.message}"


def print_result(result: PuzzleResult):
    """Default reporter which prints result line"""
    print(format_result(result))


Reporter = Callable[[PuzzleResult], None]
_reporter: Reporter | None = print_result


def set_reporter(reporter: Reporter | None) -> Reporter | None:
    """
    Set function called with every puzzle result instead of printing it. None
    disables output. Return previous reporter so it can be restored
    """
    global _reporter
    previous = _reporter
    _reporter = reporter
    return previous


@dataclass(frozen=True)
class RunOptions:
    """Options applied to every puzzle run inside `run_options`"""

    # False runs submit functions like solve functions without submitting answer
    submit: bool = True
    # sessions to run for instead of sessions of puzzle
    sessions: tuple[str, ...] | None = None


DEFAULT_RUN_OPTIONS = RunOptions()
_run_options: ContextVar[RunOptions | None] = ContextVar(
    "advent_of_code_py_run_options", default=None
)


def current_run_options() -> RunOptions:
    """Return run options of current context"""
    return _run_options.get() or DEFAULT_RUN_OPTIONS


@contextlib.contextmanager
def run_options(
    *, submit: bool = True, sessions: Iterable[str] | None = None
) -> Iterator[RunOptions]:
    """
    Context manager to change how puzzles are run, e.g. to disable submission or to
    run only for some sessions
    """
    options = RunOptions(
        submit=submit, sessions=None if sessions is None else tuple(sessions)
    )
    token = _run_options.set(options)
    try:
        yield options
    finally:
        _run_options.reset(token)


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
        groups: Iterable[str] = (),
    ):
        """Initialize _Puzzle class"""
        functools.update_wrapper(self, function)
        self.function = function
        self.year = year
        self.day = day
        self.part = part
        self.operation_type = operation_type
        self._sessions = sessions
        self.groups = tuple(groups)

    @property
    def sessions(self) -> list[str]:
        """
        Sessions to run puzzle for. Sessions of run options are used first, then
        sessions of decorator, otherwise all sessions present in config
        """
        override = current_run_options().sessions
        if override is not None:
            return list(override)
        if self._sessions is None:
            return get_all_session()
        return self._sessions

    def __repr__(self):
        """Return repr value of class which is set to function __name__"""
        return self.function.__name__

    def get_function(self):
        """Get function from a class"""
        return self.function

    def __call__(self, input: str | None = None) -> dict[str, PuzzleResult]:
        """
        Run puzzle and return mapping of session to result. Without input it runs for
        every session using their puzzle input. With custom input (e.g. example input)
        it runs once and is never submitted. Result of None is skipped
        """
        if input is not None:
            # answer of custom input is not answer of puzzle so it is never submitted
            return self._run(CUSTOM_INPUT_SESSION, input, submit=False)
        sessions = self.sessions
        if not sessions:
            raise SessionNotFoundError(NO_SESSION_MESSAGE)
        submit = (
            self.operation_type == OperationType.SUBMIT and current_run_options().submit
        )
        results = {}
        for session in sessions:
            puzzle_input = get_cache_file_data(self.year, self.day, session)
            results.update(self._run(session, puzzle_input, submit=submit))
        return results

    def _run(
        self, session: str, puzzle_input: str, submit: bool
    ) -> dict[str, PuzzleResult]:
        start = time.perf_counter()
        value = self.function(puzzle_input)
        duration = time.perf_counter() - start
        if value is None:
            return {}
        answer = str(value)
        correct = message = None
        if submit:
            message = submit_output(self.year, self.day, self.part, session, answer)
            correct = message == CORRECT_ANSWER_MESSAGE
        result = PuzzleResult(
            session=session,
            year=self.year,
            day=self.day,
            part=self.part,
            answer=answer,
            duration=duration,
            correct=correct,
            message=message,
        )
        if _reporter is not None:
            _reporter(result)
        return {session: result}


def _decorator(
    operation_type: OperationType,
    year: int,
    day: int,
    part: int,
    sessions: list[str] | None,
    groups: Iterable[str],
):
    def _action(function):
        return _Puzzle(
            function=function,
            operation_type=operation_type,
            year=year,
            day=day,
            part=part,
            sessions=sessions,
            groups=groups,
        )

    return _action


def submit(
    year: int,
    day: int,
    part: int,
    sessions: list[str] | None = None,
    groups: Iterable[str] = (),
):
    """
    Puzzle decorator used to submit a solution to advent of code server and provide
    result. If input is not provided then it downloads input and cache it for
    submitting solution. groups are custom group names used by runner CLI.
    """
    return _decorator(OperationType.SUBMIT, year, day, part, sessions, groups)


def solve(
    year: int,
    day: int,
    part: int,
    sessions: list[str] | None = None,
    groups: Iterable[str] = (),
):
    """
    Puzzle decorator used to only solve a problem & print output value. It doesn't
    submit output to advent of code server to validate whether an answer is correct
    or not. By default it downloads input from advent-of-code server. Custom input
    can be provided by calling decorated function with input value. groups are
    custom group names used by runner CLI.
    """
    return _decorator(OperationType.SOLVE, year, day, part, sessions, groups)
