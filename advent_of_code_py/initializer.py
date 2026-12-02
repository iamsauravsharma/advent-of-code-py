"""
initializer module which defines Initializer class for initializing advent of code
function runner
"""

from __future__ import annotations

import importlib
import inspect
import pkgutil
import re
from collections.abc import Callable
from types import ModuleType
from typing import Any

from .puzzle import _Puzzle

# separator between year, day and part of alias
ALIAS_SEPARATOR = "-"
# prefix of custom group name so it never clashes with an alias
GROUP_PREFIX = "@"
# built-in group of every function of a year (2026) or day (2026-1)
BUILT_IN_GROUP_PATTERN = re.compile(r"^(\d{4})(?:-(\d{1,2}))?$")


def puzzle_alias(puzzle: _Puzzle) -> str:
    """Return alias of a puzzle in format <year>-<day>-<part>"""
    return ALIAS_SEPARATOR.join(str(v) for v in (puzzle.year, puzzle.day, puzzle.part))


def _natural_sort_key(alias: str) -> list[Any]:
    """Sort key which sorts number inside text by value so 2026-2 comes before 2026-10"""
    return [
        (0, int(text)) if text.isdigit() else (1, text)
        for text in re.split(r"(\d+)", alias)
        if text
    ]


class Initializer:
    """
    Initialize class which is used to initialize an advent of code function runner.
    Initialize create a basic class which is used for adding of different
    function of advent of code solution so all of functions can be easily run with
    one simple CLI tool.
    """

    def __init__(self):
        """Initialize a Initializer class"""
        # every function takes puzzle input as optional argument. Functions decorated
        # with solve or submit use puzzle input of session when input is None
        self.function_list: dict[str, Callable[[str | None], Any]] = {}
        # custom groups added with add_group, name is stored without GROUP_PREFIX
        self.groups: dict[str, list[str]] = {}

    @classmethod
    def from_package(cls, package: str | ModuleType) -> Initializer:
        """
        Create Initializer with every solve and submit decorated function present in a
        package and its sub packages. See `add_package`
        """
        initializer = cls()
        initializer.add_package(package)
        return initializer

    def add(self, **kwargs: Callable[[str | None], Any]):
        """Add a function to a Initializer class"""
        self.function_list.update(kwargs)

    def add_package(self, package: str | ModuleType):
        """
        Import package along with all of its sub modules and add every function
        decorated with solve or submit with alias <year>-<day>-<part>.
        Raise ValueError if two different functions have same year, day and part
        """
        for puzzle in _discover_puzzles(package):
            alias = puzzle_alias(puzzle)
            existing = self.function_list.get(alias)
            if existing is not None and existing is not puzzle:
                raise ValueError(
                    f"Multiple functions found for {alias!r}: "
                    f"{qualified_name(existing)} and {qualified_name(puzzle)}"
                )
            self.function_list[alias] = puzzle

    def extend(self, another_initializer: Initializer):
        """Extends initializer with addition of another initializer to it"""
        self.function_list.update(another_initializer.get_function_list())
        for group, members in another_initializer.groups.items():
            self.groups.setdefault(group, []).extend(members)

    def add_group(self, name: str, *members: str):
        """
        Add members to a custom group. Member can be an alias, built-in group (2026
        or 2026-1) or another custom group (@name). Members are checked when group
        is resolved so group can be added before its functions
        """
        self.groups.setdefault(name.removeprefix(GROUP_PREFIX), []).extend(members)

    def resolve(self, name: str) -> list[str]:
        """
        Return aliases of a name in natural sorted order. Name can be an alias,
        built-in group of a year (2026) or day (2026-1), or custom group (@name)
        defined with add_group or groups argument of solve and submit decorator.
        Raise KeyError if name does not match anything
        """
        return self._resolve(name, ())

    def resolve_many(self, names: list[str]) -> list[str]:
        """
        Return aliases of names in order of names without duplicates. Every name is
        resolved before returning so unknown name raises KeyError early
        """
        aliases: dict[str, None] = {}
        for name in names:
            aliases.update(dict.fromkeys(self.resolve(name)))
        return list(aliases)

    def built_in_groups(self) -> dict[str, list[str]]:
        """
        Return groups which are created automatically for every year (2026) and day
        (2026-1) of functions decorated with solve or submit, with their aliases
        """
        names = set()
        for function in self.function_list.values():
            if isinstance(function, _Puzzle):
                names.add(str(function.year))
                names.add(f"{function.year}{ALIAS_SEPARATOR}{function.day}")
        return {
            name: self.resolve(name) for name in sorted(names, key=_natural_sort_key)
        }

    def group_members(self) -> dict[str, list[str]]:
        """Return every custom group (with GROUP_PREFIX) and its resolved aliases"""
        names = set(self.groups)
        for function in self.function_list.values():
            if isinstance(function, _Puzzle):
                names.update(function.groups)
        return {
            f"{GROUP_PREFIX}{name}": self.resolve(f"{GROUP_PREFIX}{name}")
            for name in sorted(names)
        }

    def _resolve(self, name: str, parents: tuple[str, ...]) -> list[str]:
        if name in self.function_list:
            return [name]
        if name.startswith(GROUP_PREFIX):
            aliases = self._resolve_custom_group(name, parents)
        elif match := BUILT_IN_GROUP_PATTERN.match(name):
            year, day = int(match[1]), match[2] and int(match[2])
            aliases = [
                alias
                for alias, function in self.function_list.items()
                if isinstance(function, _Puzzle)
                and function.year == year
                and (day is None or function.day == day)
            ]
        else:
            aliases = []
        if not aliases:
            raise KeyError(f"No function, group or year/day matches {name!r}")
        return sorted(aliases, key=_natural_sort_key)

    def _resolve_custom_group(self, name: str, parents: tuple[str, ...]) -> list[str]:
        if name in parents:
            raise KeyError(f"Group {name!r} contains itself")
        group = name.removeprefix(GROUP_PREFIX)
        aliases = {
            alias
            for alias, function in self.function_list.items()
            if isinstance(function, _Puzzle) and group in function.groups
        }
        for member in self.groups.get(group, []):
            aliases.update(self._resolve(member, (*parents, name)))
        return list(aliases)

    def run(self, function_alias: str, data: str | None = None):
        """
        Run a certain function by their name/alias. If data is provided it is passed
        to function as custom input
        """
        function = self.function_list.get(function_alias)
        if function is None:
            raise KeyError(f"No function with alias {function_alias!r} is present")
        return function(data)

    def run_all(self):
        """Run all functions which are added to `Initializer`"""
        for alias in self.sorted_aliases():
            self.run(alias)

    def sorted_aliases(self) -> list[str]:
        """Return all aliases sorted with numbers compared by value"""
        return sorted(self.function_list, key=_natural_sort_key)

    def list_functions(self):
        """List all of the function and its alias"""
        for alias in self.sorted_aliases():
            print(f"{alias:10} -> {qualified_name(self.function_list[alias])}")

    def get_function_list(self):
        """Return all function_list which contain function_alias and function"""
        return self.function_list


def qualified_name(value: Callable[..., Any]) -> str:
    function = getattr(value, "get_function", lambda: value)()
    module = inspect.getmodule(function)
    module_name = module.__name__ if module else "<unknown>"
    return f"{module_name}.{function.__name__}"


def _discover_puzzles(package: str | ModuleType) -> list[_Puzzle]:
    """Import package and its sub modules and return every puzzle defined in them"""
    if isinstance(package, str):
        package = importlib.import_module(package)
    modules = [package]
    # plain module does not have __path__ so it does not have any sub modules
    if hasattr(package, "__path__"):
        modules.extend(
            importlib.import_module(module_info.name)
            for module_info in pkgutil.walk_packages(
                package.__path__, prefix=f"{package.__name__}."
            )
        )
    puzzles: list[_Puzzle] = []
    seen: set[int] = set()
    for module in modules:
        for value in vars(module).values():
            # same puzzle can be imported in multiple modules
            if isinstance(value, _Puzzle) and id(value) not in seen:
                seen.add(id(value))
                puzzles.append(value)
    return puzzles
