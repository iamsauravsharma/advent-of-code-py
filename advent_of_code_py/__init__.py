"""
advent of code helper module. Provide CLI and library to submit and solve advent of
code problems easily.
"""

from importlib.metadata import version

from .initializer import Initializer
from .puzzle import (
    PuzzleResult,
    format_result,
    run_options,
    set_reporter,
    solve,
    submit,
)
from .runner import advent_runner

__version__ = version("advent-of-code-py")

__all__ = [
    "Initializer",
    "PuzzleResult",
    "advent_runner",
    "format_result",
    "run_options",
    "set_reporter",
    "solve",
    "submit",
]
