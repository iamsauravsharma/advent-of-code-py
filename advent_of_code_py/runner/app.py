"""Runner CLI app with run, all, list and groups command"""

from __future__ import annotations

import contextlib
import sys
from typing import TYPE_CHECKING

import typer

from ..initializer import qualified_name
from ..puzzle import run_options
from .options import (
    InputOption,
    JsonOption,
    ListJsonOption,
    NamesArgument,
    NoSubmitOption,
    OptionalNamesArgument,
    SessionsOption,
    TimeOption,
)
from .output import (
    has_incorrect,
    print_durations,
    print_json,
    results_json,
    solved_status,
)

if TYPE_CHECKING:
    from ..initializer import Initializer


def _resolve(initializer: Initializer, names: list[str]) -> list[str]:
    """Resolve names to aliases or fail before running anything"""
    try:
        return initializer.resolve_many(names)
    except KeyError as err:
        raise typer.BadParameter(err.args[0], param_hint="NAME") from err


def _run_aliases(
    initializer: Initializer,
    aliases: list[str],
    data: str | None,
    *,
    show_time: bool,
    as_json: bool,
    no_submit: bool,
    sessions: list[str] | None,
):
    """
    Run functions one by one so time is printed after each solution. Exit with code
    1 after running every function if any submitted answer is not correct so scripts
    and CI can detect it
    """
    incorrect = False
    json_output = []
    with run_options(submit=not no_submit, sessions=sessions or None):
        for alias in aliases:
            if as_json:
                # keep stdout only for JSON
                with contextlib.redirect_stdout(sys.stderr):
                    results = initializer.run(alias, data)
                json_output.extend(results_json(alias, results))
            else:
                results = initializer.run(alias, data)
                if show_time:
                    print_durations(alias, results)
            incorrect = has_incorrect(results) or incorrect
    if as_json:
        print_json(json_output)
    if incorrect:
        raise typer.Exit(1)


def create_app(initializer: Initializer) -> typer.Typer:
    """Create CLI app with run, all, list and groups command for an initializer"""
    app = typer.Typer(
        help="CLI tool created from a provided Initializer Object",
        no_args_is_help=True,
    )

    @app.command(
        "run",
        help=(
            "Run functions by alias, year (2026), day (2026-1) or custom group "
            "(@name). Exit with code 1 if any submitted answer is not correct"
        ),
    )
    def run_function(
        names: NamesArgument,
        input_file: InputOption = None,
        show_time: TimeOption = False,
        as_json: JsonOption = False,
        no_submit: NoSubmitOption = False,
        sessions: SessionsOption = None,
    ):
        aliases = _resolve(initializer, names)
        data = input_file.read() if input_file else None
        _run_aliases(
            initializer,
            aliases,
            data,
            show_time=show_time,
            as_json=as_json,
            no_submit=no_submit,
            sessions=sessions,
        )

    @app.command(
        "all",
        help=(
            "Run all function defined in a Initializer class. Exit with code 1 if any "
            "submitted answer is not correct"
        ),
    )
    def run_all_function(
        show_time: TimeOption = False,
        as_json: JsonOption = False,
        no_submit: NoSubmitOption = False,
        sessions: SessionsOption = None,
    ):
        _run_aliases(
            initializer,
            initializer.sorted_aliases(),
            None,
            show_time=show_time,
            as_json=as_json,
            no_submit=no_submit,
            sessions=sessions,
        )

    @app.command(
        "list",
        help=(
            "List functions with their alias and solved status from cache (✓ solved "
            "for every session). Does not make any request"
        ),
    )
    def list_functions(
        names: OptionalNamesArgument = None,
        as_json: ListJsonOption = False,
        sessions: SessionsOption = None,
    ):
        aliases = (
            _resolve(initializer, names) if names else initializer.sorted_aliases()
        )
        functions = initializer.get_function_list()
        entries = []
        with run_options(sessions=sessions or None):
            for alias in aliases:
                entries.append(
                    {
                        "alias": alias,
                        "function": qualified_name(functions[alias]),
                        "status": solved_status(functions[alias]),
                    }
                )
        if as_json:
            print_json(entries)
            return
        width = max((len(entry["alias"]) for entry in entries), default=0)
        for entry in entries:
            status = entry["status"] or ""
            typer.echo(f"{entry['alias']:<{width}}  {status:<5} -> {entry['function']}")

    @app.command(
        "groups",
        help=(
            "List groups with their aliases: custom groups (@name) and groups created "
            "automatically for every year (2026) and day (2026-1)"
        ),
    )
    def list_groups(as_json: ListJsonOption = False):
        groups = initializer.group_members() | initializer.built_in_groups()
        if as_json:
            print_json(groups)
            return
        width = max((len(group) for group in groups), default=0)
        for group, aliases in groups.items():
            typer.echo(f"{group:<{width}}  {', '.join(aliases)}")

    return app
