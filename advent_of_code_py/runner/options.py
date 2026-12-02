"""Options shared by commands of runner CLI"""

from typing import Annotated

import typer

TimeOption = Annotated[
    bool,
    typer.Option(
        "--time",
        "-t",
        help="Print time taken by each solution, excluding input download and submit",
    ),
]
JsonOption = Annotated[
    bool,
    typer.Option(
        "--json",
        help=(
            "Print results as JSON. Answer lines and output of solutions are printed "
            "to stderr so stdout only contains JSON"
        ),
    ),
]
ListJsonOption = Annotated[
    bool, typer.Option("--json", help="Print output as JSON instead of text")
]
NoSubmitOption = Annotated[
    bool,
    typer.Option(
        "--no-submit",
        help="Run functions decorated with submit without submitting answer",
    ),
]
SessionsOption = Annotated[
    list[str] | None,
    typer.Option(
        "--session",
        "-s",
        help="Run only for this session instead of sessions of function [repeatable]",
    ),
]
InputOption = Annotated[
    typer.FileText | None,
    typer.Option(
        "--input",
        "-i",
        help=(
            "Run with input from a file (use - for stdin) instead of puzzle input. "
            "Answer is never submitted"
        ),
    ),
]
NamesArgument = Annotated[
    list[str],
    typer.Argument(
        metavar="NAME",
        help=(
            "Alias, year (2026), day (2026-1) or custom group (@name). Multiple names "
            "can be passed"
        ),
    ),
]
OptionalNamesArgument = Annotated[
    list[str] | None,
    typer.Argument(
        metavar="NAME",
        help="Only list these aliases, years (2026), days (2026-1) or groups (@name)",
    ),
]
