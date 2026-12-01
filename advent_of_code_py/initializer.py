"""
initializer module which defines Initializer class for initializing advent of code
function runner
"""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any


class Initializer:
    """
    Initialize class which is used to initialize an advent of code function runner.
    Initialize create a basic class which is used for adding of different
    function of advent of code solution so all of functions can be easily run with
    one simple CLI tool.
    """

    def __init__(self):
        """Initialize a Initializer class"""
        self.function_list: dict[str, Callable[[], Any]] = {}

    def add(self, **kwargs: Callable[[], Any]):
        """Add a function to a Initializer class"""
        self.function_list.update(kwargs)

    def extend(self, another_initializer: Initializer):
        """Extends initializer with addition of another initializer to it"""
        self.function_list.update(another_initializer.get_function_list())

    def run(self, function_alias: str):
        """Run a certain function by their name/alias"""
        function = self.function_list.get(function_alias)
        if function is None:
            raise KeyError(f"No function with alias {function_alias!r} is present")
        return function()

    def run_all(self):
        """Run all functions which are added to `Initializer`"""
        for function in self.function_list.values():
            function()

    def list_functions(self):
        """List all of the function and its alias"""
        for alias, value in self.function_list.items():
            function = getattr(value, "get_function", lambda v=value: v)()
            module = inspect.getmodule(function)
            module_name = module.__name__ if module else "<unknown>"
            print(f"{alias:10} -> {module_name}.{function.__name__}")

    def get_function_list(self):
        """Return all function_list which contain function_alias and function"""
        return self.function_list
