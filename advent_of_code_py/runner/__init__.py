"""Advent of code runner for creating CLI for solution for easy execution"""

import functools

from .app import create_app
from .output import format_duration

__all__ = ["advent_runner", "create_app", "format_duration"]


def advent_runner(func=None):
    """
    Advent of code runner decorator which decorates a function for a simple CLI
    tool creation. Function which is decorated using a advent of code runner should
    return a Initializer class so it can create a CLI from Initializer class object.
    Can be used both as `@advent_runner` and `@advent_runner()`.
    """
    if func is None:
        return advent_runner

    @functools.wraps(func)
    def create_command():
        return create_app(func())()

    return create_command
