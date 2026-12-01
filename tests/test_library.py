import datetime
import stat
import sys

import pytest
from click.testing import CliRunner

from advent_of_code_py import (
    Initializer,
    advent_runner,
    cache_file,
    cli,
    config_file,
    puzzle,
    server_action,
    solve,
    submit,
    utils,
)


class FakeResponse:
    def __init__(self, status_code: int, text: str):
        self.status_code = status_code
        self.text = text


def test_config_add_on_fresh_install_is_private():
    result = CliRunner().invoke(cli.main, ["config", "add", "me", "secret"])
    assert result.exit_code == 0, result.output
    assert config_file.get_session_value("me") == "secret"
    assert config_file.get_all_session() == ["me"]
    if sys.platform != "win32":
        mode = stat.S_IMODE(config_file.config_file_path().stat().st_mode)
        assert mode == 0o600


def test_config_remove_missing_session():
    with pytest.raises(config_file.SessionNotFoundError):
        config_file.delete_from_json("missing")


def test_submission_history_roundtrip():
    assert cache_file.last_submitted_answer_message(2020, 1, 1, "s", "42") == ""
    cache_file.save_submitted_answer(2020, 1, 1, "s", "42", "Your answer is too low")
    cache_file.save_submitted_answer(2020, 1, 2, "s", "a:b", "Your answer is too high")
    lookup = cache_file.last_submitted_answer_message
    assert lookup(2020, 1, 1, "s", "42") == "Your answer is too low"
    assert lookup(2020, 1, 2, "s", "a:b") == "Your answer is too high"
    assert lookup(2020, 1, 2, "s", "42") == ""
    assert lookup(2020, 1, 1, "s", "4") == ""


def test_submission_cooldown():
    assert not cache_file.check_less_than_one_min_submission(2020, 1, "s")
    cache_file.save_last_submission_time(2020, 1, "s")
    assert cache_file.check_less_than_one_min_submission(2020, 1, "s")


def test_download_error_is_not_cached(monkeypatch):
    config_file.add_to_json(s="secret")
    monkeypatch.setattr(
        server_action.requests, "get", lambda *a, **k: FakeResponse(404, "Not found")
    )
    with pytest.raises(server_action.InputDownloadError):
        server_action.download_input(2020, 1, "s")
    assert not cache_file.input_data_is_downloaded(2020, 1, "s")


def test_solve_uses_input_of_each_session(monkeypatch):
    config_file.add_to_json(a="1", b="2")
    responses = {"1": "input a", "2": "input b"}
    monkeypatch.setattr(
        server_action.requests,
        "get",
        lambda url, cookies, **k: FakeResponse(200, responses[cookies["session"]]),
    )

    @solve(2020, 1, 1)
    def part_1(data):
        return data.upper()

    assert part_1() == {"a": "INPUT A", "b": "INPUT B"}
    assert part_1("custom") == {"a": "CUSTOM", "b": "CUSTOM"}
    assert part_1.__name__ == "part_1"


def test_submit_skips_none_and_reports_result(monkeypatch, capsys):
    config_file.add_to_json(s="secret")
    posted = []

    def fake_post(url, data, **kwargs):
        posted.append(data)
        return FakeResponse(200, "That's the right answer!")

    monkeypatch.setattr(server_action.requests, "post", fake_post)
    # puzzle page of unsolved puzzle
    monkeypatch.setattr(
        server_action.requests, "get", lambda *a, **k: FakeResponse(200, "<p></p>")
    )

    @submit(2020, 1, 1)
    def nothing(data):
        return None

    assert nothing("x") == {}
    assert posted == []

    @submit(2020, 1, 1)
    def answer(data):
        return 42

    assert answer("x") == {"s": "42"}
    assert posted == [{"level": 1, "answer": "42"}]
    assert "✓" in capsys.readouterr().out
    # resubmitting same answer is served from cache
    answer("x")
    assert len(posted) == 1


def test_days_in_year(monkeypatch):
    now = datetime.datetime(2025, 12, 20, tzinfo=utils.AOC_TIMEZONE)
    monkeypatch.setattr(utils, "_now", lambda: now)
    assert utils.get_current_year() == 2025
    assert utils.get_day() == 12
    assert utils.get_day(2024) == 25


@pytest.mark.parametrize("decorator", [advent_runner, advent_runner()])
def test_runner(decorator, capsys, monkeypatch):
    @solve(2020, 1, 1, session_list=["s"])
    def part_1(data):
        return "ok"

    @decorator
    def main_cli():
        initializer = Initializer()
        initializer.add(p1=lambda: part_1("x"), raw=part_1)
        return initializer

    monkeypatch.setattr(sys, "argv", ["prog", "list"])
    with pytest.raises(SystemExit) as exit_info:
        main_cli()
    assert exit_info.value.code == 0
    assert "raw" in capsys.readouterr().out

    monkeypatch.setattr(sys, "argv", ["prog", "run", "missing"])
    with pytest.raises(SystemExit) as exit_info:
        main_cli()
    assert exit_info.value.code == 2


def test_puzzle_sessions_resolved_lazily():
    @solve(2020, 1, 1)
    def part_1(data):
        return data

    config_file.add_to_json(late="value")
    assert isinstance(part_1, puzzle._Puzzle)
    assert part_1.sessions == ["late"]


def test_solve_custom_input_without_session():
    @solve(2020, 1, 1)
    def part_1(data):
        return len(data)

    assert part_1("abc") == {"_input": "3"}
    with pytest.raises(config_file.SessionNotFoundError):
        part_1()

    @submit(2020, 1, 1)
    def part_2(data):
        return 1

    with pytest.raises(config_file.SessionNotFoundError):
        part_2("abc")


def test_reserved_session_name():
    result = CliRunner().invoke(cli.main, ["config", "add", "_input", "secret"])
    assert result.exit_code == 2
    assert "reserved" in result.output
    with pytest.raises(config_file.ReservedSessionNameError):
        config_file.add_to_json(_other="secret")
    config_file.add_to_json(input="secret")
    assert config_file.get_all_session() == ["input"]


SOLVED_PAGE = (
    "<p>Your puzzle answer was <code>11</code>.</p>"
    "<p>Your puzzle answer was <code>22</code>.</p>"
)


@pytest.mark.parametrize(
    ("part", "answer", "message"),
    [
        (1, 11, server_action.CORRECT_ANSWER_MESSAGE),
        (2, 22, server_action.CORRECT_ANSWER_MESSAGE),
        (1, 99, "Already solved with a different answer 11"),
    ],
)
def test_submit_already_solved_part_is_not_submitted(
    monkeypatch, part, answer, message
):
    config_file.add_to_json(s="secret")
    monkeypatch.setattr(
        server_action.requests, "get", lambda *a, **k: FakeResponse(200, SOLVED_PAGE)
    )

    @submit(2020, 1, part)
    def solution(data):
        return answer

    solution("x")
    # result is cached so next run does not need any request
    assert (
        cache_file.last_submitted_answer_message(2020, 1, part, "s", str(answer))
        == message
    )


def test_submit_locked_part(monkeypatch):
    config_file.add_to_json(s="secret")
    page = "<p>Your puzzle answer was <code>11</code>.</p>"
    monkeypatch.setattr(
        server_action.requests, "get", lambda *a, **k: FakeResponse(200, page)
    )
    monkeypatch.setattr(
        server_action.requests,
        "post",
        lambda *a, **k: FakeResponse(200, "You don't seem to be solving the right"),
    )
    message = server_action.submit_output(2020, 1, 2, "s", "5")
    assert message == server_action.LOCKED_LEVEL_MESSAGE


def test_submission_message_can_contain_any_character():
    message = "line: one\nline: two"
    cache_file.save_submitted_answer(2020, 1, 1, "s", "42", message)
    assert cache_file.last_submitted_answer_message(2020, 1, 1, "s", "42") == message
