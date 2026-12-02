"""Advent of code runner for creating CLI for solution for easy execution"""

from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Annotated

import typer

if TYPE_CHECKING:
    from .initializer import Initializer


def create_app(initializer: Initializer) -> typer.Typer:
    """Create CLI app with run, all and list command for functions of initializer"""
    app = typer.Typer(
        help="CLI tool created from a provided Initializer Object",
        no_args_is_help=True,
    )

    @app.command("run", help="Run functions by alias. Multiple aliases can be passed")
    def run_function(
        names: Annotated[
            list[str], typer.Argument(metavar="NAME", help="Aliases to run")
        ],
        input_file: Annotated[
            typer.FileText | None,
            typer.Option(
                "--input",
                "-i",
                help=(
                    "Run with input from a file (use - for stdin) instead of puzzle "
                    "input. Answer is never submitted"
                ),
            ),
        ] = None,
    ):
        for name in names:
            if name not in initializer.get_function_list():
                raise typer.BadParameter(
                    f"no function with alias {name!r}", param_hint="NAME"
                )
        data = input_file.read() if input_file else None
        for name in names:
            initializer.run(name, data)

    @app.command("all", help="Run all function defined in a Initializer class")
    def run_all_function():
        initializer.run_all()

    @app.command("list", help="List all of the available function")
    def list_functions():
        initializer.list_functions()

    return app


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
