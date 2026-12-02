"""Output helpers of runner CLI"""

import json
from dataclasses import asdict
from typing import Any

import typer

from ..cache_file import correct_answer
from ..puzzle import PuzzleResult, _Puzzle


def format_duration(seconds: float) -> str:
    """Format duration in a readable unit e.g. 512.0 µs, 12.4 ms or 1.25 s"""
    if seconds < 1e-3:
        return f"{seconds * 1e6:.1f} µs"
    if seconds < 1:
        return f"{seconds * 1e3:.1f} ms"
    return f"{seconds:.2f} s"


def print_json(data: Any):
    """Print data as indented JSON"""
    typer.echo(json.dumps(data, indent=2, ensure_ascii=False))


def puzzle_results(results: Any) -> list[PuzzleResult]:
    """Return puzzle results from value returned by a function"""
    if not isinstance(results, dict):
        return []
    return [result for result in results.values() if isinstance(result, PuzzleResult)]


def has_incorrect(results: Any) -> bool:
    """Return True if any submitted answer of a function is not correct"""
    return any(result.correct is False for result in puzzle_results(results))


def print_durations(alias: str, results: Any):
    """Print duration of every puzzle result returned by a function"""
    for result in puzzle_results(results):
        typer.echo(f"{result.session}:{alias} took {format_duration(result.duration)}")


def results_json(alias: str, results: Any) -> list[dict[str, Any]]:
    """JSON entries of every puzzle result returned by a function"""
    return [{"alias": alias} | asdict(result) for result in puzzle_results(results)]


def solved_status(function: Any) -> str | None:
    """
    Return solved status of a function from cache without any request: "✓" when
    every session has correct answer, "<solved>/<sessions>" when only some have, ""
    when none. None for function which is not decorated with solve or submit
    """
    if not isinstance(function, _Puzzle):
        return None
    sessions = function.sessions
    solved = sum(
        correct_answer(function.year, function.day, function.part, session) is not None
        for session in sessions
    )
    if sessions and solved == len(sessions):
        return "✓"
    return f"{solved}/{len(sessions)}" if solved else ""
