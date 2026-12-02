import datetime
import pathlib
import stat
import sys
import time

import pytest
from typer.testing import CliRunner

from advent_of_code_py import (
    Initializer,
    PuzzleResult,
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


def answers(results):
    """Return mapping of session to answer from puzzle results"""
    return {session: result.answer for session, result in results.items()}


class FakeResponse:
    def __init__(self, status_code: int, text: str):
        self.status_code = status_code
        self.text = text


def test_config_add_on_fresh_install_is_private(monkeypatch):
    fake_server(monkeypatch)
    result = CliRunner().invoke(cli.app, ["config", "add", "me", "secret"])
    assert result.exit_code == 0, result.output
    assert "Added session 'me' (logged in as Tester)" in result.stdout
    assert config_file.get_session_value("me") == "secret"
    assert config_file.get_all_session() == ["me"]
    check_result = config_file.get_check_result("me")
    assert check_result["valid"] is True
    assert check_result["user"] == "Tester"
    if sys.platform != "win32":
        mode = stat.S_IMODE(config_file.config_file_path().stat().st_mode)
        assert mode == 0o600


def test_config_add_invalid_or_offline_session_is_saved_with_warning(monkeypatch):
    fake_server(monkeypatch)
    result = CliRunner().invoke(cli.app, ["config", "add", "old", "expired"])
    assert result.exit_code == 0
    assert "Warning: session 'old' is invalid or expired" in result.stderr
    assert config_file.get_check_result("old")["valid"] is False

    def failing_get(*args, **kwargs):
        raise server_action.requests.ConnectionError("offline")

    monkeypatch.setattr(server_action.requests, "get", failing_get)
    result = CliRunner().invoke(cli.app, ["config", "add", "new", "value"])
    assert result.exit_code == 0
    assert "could not check (ConnectionError)" in result.stderr
    # nothing is known about session which could not be checked
    assert config_file.get_check_result("new") is None
    assert config_file.get_session_value("new") == "value"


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

    assert answers(part_1()) == {"a": "INPUT A", "b": "INPUT B"}
    # custom input runs once and is labelled as custom input
    assert answers(part_1("custom")) == {"_input": "CUSTOM"}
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
    cache_file.save_input_to_cache(2020, 1, "s", "x")

    @submit(2020, 1, 1)
    def nothing(data):
        return None

    assert answers(nothing()) == {}
    assert posted == []

    @submit(2020, 1, 1)
    def answer(data):
        return 42

    assert answers(answer()) == {"s": "42"}
    assert posted == [{"level": 1, "answer": "42"}]
    assert "✓" in capsys.readouterr().out
    # resubmitting same answer is served from cache
    answer()
    assert len(posted) == 1


def test_days_in_year(monkeypatch):
    now = datetime.datetime(2025, 12, 20, tzinfo=utils.AOC_TIMEZONE)
    monkeypatch.setattr(utils, "_now", lambda: now)
    assert utils.get_current_year() == 2025
    assert utils.get_day() == 12
    assert utils.get_day(2024) == 25


@pytest.mark.parametrize("decorator", [advent_runner, advent_runner()])
def test_runner(decorator, capsys, monkeypatch):
    @solve(2020, 1, 1, sessions=["s"])
    def part_1(data):
        return "ok"

    @decorator
    def main_cli():
        initializer = Initializer()
        initializer.add(p1=part_1, raw=part_1)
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

    assert answers(part_1("abc")) == {"_input": "3"}
    with pytest.raises(config_file.SessionNotFoundError):
        part_1()

    @submit(2020, 1, 1)
    def part_2(data):
        return 1

    # custom input is never submitted so it does not need a session. Any request
    # would fail as network is disabled in tests
    assert answers(part_2("abc")) == {"_input": "1"}
    with pytest.raises(config_file.SessionNotFoundError):
        part_2()


def test_reserved_session_name():
    result = CliRunner().invoke(cli.app, ["config", "add", "_input", "secret"])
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

    cache_file.save_input_to_cache(2020, 1, "s", "x")

    @submit(2020, 1, part)
    def solution(data):
        return answer

    assert solution()["s"].message == message
    # correct answer from puzzle page is saved without adding a submission
    assert cache_file.correct_answer(2020, 1, part, "s") == ("11", "22")[part - 1]
    assert cache_file.submissions(2020, 1, part, "s") == []

    # next run does not need any request
    def blocked(*args, **kwargs):
        raise AssertionError("request should not be made")

    monkeypatch.setattr(server_action.requests, "get", blocked)
    assert solution()["s"].message == message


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


def _write_package(root, name, files):
    for relative_path, content in files.items():
        path = root / name / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)


SOLUTION_FILE = """
from advent_of_code_py import solve


@solve({year}, {day}, 1, sessions=["s"])
def part_1(data):
    return "{year}-{day}-1"


@solve({year}, {day}, 2, sessions=["s"])
def part_2(data):
    return "{year}-{day}-2"
"""


@pytest.fixture
def solutions_package(tmp_path, monkeypatch, request):
    name = f"solutions_{request.node.name}".replace("[", "_").replace("]", "_")
    files = {"__init__.py": ""}
    for year, days in {2025: (2, 10), 2026: (1,)}.items():
        files[f"year_{year}/__init__.py"] = ""
        for day in days:
            files[f"year_{year}/day{day:02}.py"] = SOLUTION_FILE.format(
                year=year, day=day
            )
    _write_package(tmp_path, name, files)
    monkeypatch.syspath_prepend(str(tmp_path))
    # inputs are cached so running solution does not need any request
    config_file.add_to_json(s="secret")
    for year, days in {2025: (2, 10), 2026: (1,)}.items():
        for day in days:
            cache_file.save_input_to_cache(year, day, "s", "input")
    return name


def test_from_package_discovers_and_sorts(solutions_package, capsys):
    initializer = Initializer.from_package(solutions_package)
    assert initializer.sorted_aliases() == [
        "2025-2-1",
        "2025-2-2",
        "2025-10-1",
        "2025-10-2",
        "2026-1-1",
        "2026-1-2",
    ]
    initializer.list_functions()
    assert f"{solutions_package}.year_2025.day10.part_1" in capsys.readouterr().out


def test_run_by_alias(solutions_package):
    initializer = Initializer.from_package(solutions_package)
    assert answers(initializer.run("2026-1-1")) == {"s": "2026-1-1"}
    # group of aliases is not supported
    with pytest.raises(KeyError):
        initializer.run("2026-1")


def test_add_package_keeps_manual_aliases(solutions_package):
    initializer = Initializer()
    initializer.add(custom=lambda data: "custom")
    initializer.add_package(solutions_package)
    # adding same package again does not raise for same functions
    initializer.add_package(solutions_package)
    assert initializer.run("custom") == "custom"
    assert len(initializer.get_function_list()) == 7


def test_add_package_duplicate_alias(tmp_path, monkeypatch):
    _write_package(
        tmp_path,
        "duplicate_solutions",
        {
            "__init__.py": "",
            "first.py": SOLUTION_FILE.format(year=2026, day=1),
            "second.py": SOLUTION_FILE.format(year=2026, day=1),
        },
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    with pytest.raises(ValueError, match="Multiple functions found for '2026-1-1'"):
        Initializer.from_package("duplicate_solutions")


def test_config_list_uses_saved_check_result(monkeypatch):
    secret = "53616c7465645f5fabcdef"
    fake_server(monkeypatch, valid_sessions=(secret,))
    config_file.add_to_json(
        me=secret, longer="expired_value_9876", unchecked="never_checked_1234"
    )
    CliRunner().invoke(cli.app, ["config", "check", "me", "longer"])

    def blocked(*args, **kwargs):
        raise AssertionError("config list must not make request")

    monkeypatch.setattr(server_action.requests, "get", blocked)
    result = CliRunner().invoke(cli.app, ["config", "list"])
    assert result.exit_code == 0, result.output
    assert secret not in result.output
    assert result.stdout.splitlines() == [
        "longer    = ********9876 (invalid or expired)",
        "me        = ********cdef (Tester)",
        "unchecked = ********1234 (unknown, run `aocpy config check`)",
    ]


def test_config_list_suggests_check_for_old_result(monkeypatch):
    config_file.add_to_json(me="53616c7465645f5fabcdef")
    config_file.save_check_result("me", True, "Tester")
    later = time.time() + 31 * 24 * 60 * 60
    monkeypatch.setattr(cli.config.time, "time", lambda: later)
    result = CliRunner().invoke(cli.app, ["config", "list"])
    assert "checked long ago, run `aocpy config check`" in result.stdout


def test_changing_session_value_resets_check_result():
    config_file.add_to_json(me="first")
    config_file.save_check_result("me", True, "Tester")
    config_file.add_to_json(me="first")
    assert config_file.get_check_result("me")["user"] == "Tester"
    config_file.add_to_json(me="second")
    assert config_file.get_check_result("me") is None


def test_config_check_network_error_keeps_saved_result(monkeypatch):
    config_file.add_to_json(me="53616c7465645f5fabcdef")
    config_file.save_check_result("me", True, "Tester")

    def failing_get(*args, **kwargs):
        raise server_action.requests.ConnectionError("offline")

    monkeypatch.setattr(server_action.requests, "get", failing_get)
    result = CliRunner().invoke(cli.app, ["config", "check"])
    assert result.exit_code == 1
    assert config_file.get_check_result("me")["user"] == "Tester"


def test_runner_multiple_names_and_input_file(
    solutions_package, capsys, monkeypatch, tmp_path
):
    @advent_runner
    def main_cli():
        return Initializer.from_package(solutions_package)

    def invoke(*args):
        monkeypatch.setattr(sys, "argv", ["prog", *args])
        with pytest.raises(SystemExit) as exit_info:
            main_cli()
        return exit_info.value.code, capsys.readouterr().out

    code, out = invoke("run", "2026-1-1", "2025-2-2")
    assert code == 0
    assert out.splitlines() == ["s:2026-1-1: 2026-1-1", "s:2025-2-2: 2025-2-2"]

    example = tmp_path / "example.txt"
    example.write_text("example")
    code, out = invoke("run", "2026-1-1", "2026-1-2", "--input", str(example))
    assert code == 0
    assert out.splitlines() == [
        "_input:2026-1-1: 2026-1-1",
        "_input:2026-1-2: 2026-1-2",
    ]

    # unknown name or group fails before running anything
    code, out = invoke("run", "2026-1-1", "2030")
    assert code == 2
    assert out == ""


def test_run_passes_custom_input():
    received = []
    initializer = Initializer()
    initializer.add(with_input=received.append)
    initializer.run("with_input")
    initializer.run("with_input", "data")
    # None means puzzle input of session is used by solve and submit functions
    assert received == [None, "data"]


def test_submit_with_custom_input_is_never_submitted(capsys):
    config_file.add_to_json(s="secret")

    @submit(2020, 1, 1)
    def part_1(data):
        return len(data)

    # any request would raise as network is disabled in tests
    assert answers(part_1("example")) == {"_input": "7"}
    assert capsys.readouterr().out == "_input:2020-1-1: 7\n"
    assert cache_file.last_submitted_answer_message(2020, 1, 1, "s", "7") == ""


CALENDAR_PAGE = (
    '<a aria-label="Day 1, two stars" href="/2026/day/1">'
    '<a aria-label="Day 2, one star" href="/2026/day/2">'
    '<a aria-label="Day 3" href="/2026/day/3">'
)
SETTINGS_PAGE = '<div class="user">Tester <span class="star-count">3*</span></div>'


def fake_server(monkeypatch, valid_sessions=("secret",)):
    """Fake settings and calendar page. Only sessions in valid_sessions are valid"""

    def fake_get(url, cookies, **kwargs):
        if cookies["session"] not in valid_sessions:
            return FakeResponse(500, "")
        if url.endswith("/settings"):
            return FakeResponse(200, SETTINGS_PAGE)
        return FakeResponse(200, CALENDAR_PAGE)

    monkeypatch.setattr(server_action.requests, "get", fake_get)


def test_year_stars_and_logged_in_user(monkeypatch):
    fake_server(monkeypatch)
    assert server_action.year_stars(2026, "secret") == {1: 2, 2: 1, 3: 0}
    assert server_action.logged_in_user("secret") == "Tester"
    assert server_action.logged_in_user("expired") is None
    with pytest.raises(server_action.StatusError):
        server_action.year_stars(2026, "expired")


def test_status_command(monkeypatch):
    fake_server(monkeypatch)
    config_file.add_to_json(me="secret")
    result = CliRunner().invoke(cli.app, ["status", "-y", "2026"])
    assert result.exit_code == 0, result.output
    lines = result.output.splitlines()
    assert lines[0] == "me 2026: 3/24 stars"
    assert lines[1:5] == [
        "  day  1  ★★",
        "  day  2  ★☆",
        "  day  3  ☆☆",
        "  day  4  locked",
    ]
    assert len(lines) == 1 + 12


def test_status_command_errors(monkeypatch):
    fake_server(monkeypatch)
    result = CliRunner().invoke(cli.app, ["status"])
    assert result.exit_code == 1
    assert "No session configured" in result.output
    config_file.add_to_json(me="expired")
    result = CliRunner().invoke(cli.app, ["status", "-y", "2026"])
    assert result.exit_code == 1
    assert "Failed to fetch status of 2026" in result.output


def test_config_check(monkeypatch):
    fake_server(monkeypatch)
    config_file.add_to_json(good="secret", old="expired")
    result = CliRunner().invoke(cli.app, ["config", "check", "good"])
    assert result.exit_code == 0
    assert result.output == "good: valid (logged in as Tester)\n"
    result = CliRunner().invoke(cli.app, ["config", "check"])
    assert result.exit_code == 1
    assert result.output.splitlines() == [
        "good: valid (logged in as Tester)",
        "old: invalid or expired",
    ]
    result = CliRunner().invoke(cli.app, ["config", "check", "missing"])
    assert result.exit_code == 2


def test_config_check_network_error(monkeypatch):
    def failing_get(*args, **kwargs):
        raise server_action.requests.ConnectionError("offline")

    monkeypatch.setattr(server_action.requests, "get", failing_get)
    config_file.add_to_json(good="secret")
    result = CliRunner().invoke(cli.app, ["config", "check"])
    assert result.exit_code == 1
    assert result.output == "good: could not check (ConnectionError)\n"


def test_config_rename_moves_cache():
    config_file.add_to_json(old="secret", other="value")
    cache_file.save_input_to_cache(2026, 1, "old", "input")
    result = CliRunner().invoke(cli.app, ["config", "rename", "old", "new"])
    assert result.exit_code == 0, result.output
    # config is saved with sorted keys
    assert config_file.get_all_session() == ["new", "other"]
    assert config_file.get_session_value("new") == "secret"
    assert not cache_file.session_cache_path("old").exists()
    assert cache_file.input_data_is_downloaded(2026, 1, "new")


@pytest.mark.parametrize(
    ("args", "hint"),
    [
        (["missing", "new"], "OLD"),
        (["old", "other"], "NEW"),
        (["old", "_reserved"], "NEW"),
    ],
)
def test_config_rename_invalid(args, hint):
    config_file.add_to_json(old="secret", other="value")
    result = CliRunner().invoke(cli.app, ["config", "rename", *args])
    assert result.exit_code == 2
    assert hint in result.output
    assert config_file.get_all_session() == ["old", "other"]


def test_config_rename_cache_conflict():
    config_file.add_to_json(old="secret")
    cache_file.save_input_to_cache(2026, 1, "old", "old input")
    cache_file.save_input_to_cache(2026, 1, "new", "leftover input")
    result = CliRunner().invoke(cli.app, ["config", "rename", "old", "new"])
    assert result.exit_code == 1
    assert "already exists" in result.output
    # nothing changed
    assert config_file.get_all_session() == ["old"]
    assert cache_file.input_data_is_downloaded(2026, 1, "old")


def test_user_agent_identifies_library():
    from email.utils import parseaddr
    from importlib.metadata import metadata

    package_metadata = metadata("advent-of-code-py")
    _, contact = parseaddr(package_metadata["Author-email"])
    assert server_action.HEADERS["User-Agent"] == (
        f"advent-of-code-py/{package_metadata['Version']} "
        f"(github.com/iamsauravsharma/advent-of-code-py by {contact})"
    )
    assert "@" in contact


def test_env_session_is_fallback(monkeypatch):
    assert config_file.get_all_session() == []
    with pytest.raises(config_file.SessionNotFoundError, match="AOC_SESSION"):
        config_file.get_session_value("_env")
    monkeypatch.setenv("AOC_SESSION", " env-secret \n")
    assert config_file.get_all_session() == ["_env"]
    assert config_file.get_session_value("_env") == "env-secret"
    # config sessions are used when present but env session can be selected
    config_file.add_to_json(me="secret")
    assert config_file.get_all_session() == ["me"]
    assert config_file.get_session_value("_env") == "env-secret"


def test_env_session_used_for_solve(monkeypatch):
    monkeypatch.setenv("AOC_SESSION", "env-secret")
    monkeypatch.setattr(
        server_action.requests,
        "get",
        lambda url, cookies, **k: FakeResponse(200, f"input of {cookies['session']}"),
    )

    @solve(2026, 1, 1)
    def part_1(data):
        return data

    assert answers(part_1()) == {"_env": "input of env-secret"}
    assert cache_file.input_data_is_downloaded(2026, 1, "_env")


def test_no_session_message_mentions_env(capsys):
    result = CliRunner().invoke(cli.app, ["status"])
    assert result.exit_code == 1
    assert "AOC_SESSION" in result.output


def test_cache_path():
    result = CliRunner().invoke(cli.app, ["cache", "path"])
    assert result.exit_code == 0
    assert result.output.strip() == str(cache_file.cache_root())


def _fill_cache():
    for session, year, day in [
        ("a", 2025, 1),
        ("a", 2026, 1),
        ("a", 2026, 10),
        ("a", 2026, 2),
        ("old", 2026, 1),
    ]:
        cache_file.save_input_to_cache(year, day, session, "input")
        cache_file.save_submitted_answer(year, day, 1, session, "1", "message")


def test_cache_clear_with_filters():
    _fill_cache()
    result = CliRunner().invoke(
        cli.app, ["cache", "clear", "-y", "2026", "-s", "a", "--yes"]
    )
    assert result.exit_code == 0, result.output
    assert result.output.splitlines() == [
        f"  {pathlib.Path('a', '2026', '1')}",
        f"  {pathlib.Path('a', '2026', '2')}",
        f"  {pathlib.Path('a', '2026', '10')}",
        "Cleared cache of 3 day(s)",
    ]
    root = cache_file.cache_root()
    # empty year folder is removed, other year and session stay
    assert not (root / "a" / "2026").exists()
    assert cache_file.input_data_is_downloaded(2025, 1, "a")
    assert cache_file.input_data_is_downloaded(2026, 1, "old")
    assert cache_file.last_submitted_answer_message(2026, 1, 1, "old", "1") == "message"


def test_cache_clear_all_removes_session_folders():
    _fill_cache()
    result = CliRunner().invoke(cli.app, ["cache", "clear", "--yes"])
    assert result.exit_code == 0
    assert result.output.splitlines()[-1] == "Cleared cache of 5 day(s)"
    assert list(cache_file.cache_root().iterdir()) == []


def test_cache_clear_asks_confirmation():
    _fill_cache()
    result = CliRunner().invoke(cli.app, ["cache", "clear", "-d", "1"], input="n\n")
    assert result.exit_code == 1
    assert "Aborted" in result.output
    assert cache_file.input_data_is_downloaded(2026, 1, "a")
    result = CliRunner().invoke(cli.app, ["cache", "clear", "-d", "1"], input="y\n")
    assert result.exit_code == 0
    assert not cache_file.input_data_is_downloaded(2026, 1, "a")
    assert not cache_file.input_data_is_downloaded(2025, 1, "a")
    assert cache_file.input_data_is_downloaded(2026, 2, "a")


def test_cache_clear_nothing():
    result = CliRunner().invoke(cli.app, ["cache", "clear", "-y", "2015"])
    assert result.exit_code == 0
    assert result.output == "Nothing to clear\n"


def test_puzzle_result_has_duration(monkeypatch):
    times = iter([10.0, 10.25])
    monkeypatch.setattr(puzzle.time, "perf_counter", lambda: next(times))

    @solve(2026, 1, 1)
    def part_1(data):
        return 42

    result = part_1("example")["_input"]
    assert result == PuzzleResult(
        session="_input", year=2026, day=1, part=1, answer="42", duration=0.25
    )
    assert str(result) == "42"


@pytest.mark.parametrize(
    ("seconds", "text"),
    [(0.0005, "500.0 µs"), (0.0124, "12.4 ms"), (1.254, "1.25 s")],
)
def test_format_duration(seconds, text):
    from advent_of_code_py.runner import format_duration

    assert format_duration(seconds) == text


def test_runner_time_option(solutions_package, capsys, monkeypatch):
    @advent_runner
    def main_cli():
        initializer = Initializer.from_package(solutions_package)
        # manual function which does not return puzzle result has no time
        initializer.add(custom=lambda data: "custom")
        return initializer

    # every solution takes 12.4 ms
    times = iter([0.0, 0.0124] * 20)
    monkeypatch.setattr(puzzle.time, "perf_counter", lambda: next(times))

    def invoke(*args):
        monkeypatch.setattr(sys, "argv", ["prog", *args])
        with pytest.raises(SystemExit) as exit_info:
            main_cli()
        assert exit_info.value.code == 0
        return capsys.readouterr().out.splitlines()

    assert invoke("run", "2026-1-1", "custom", "--time") == [
        "s:2026-1-1: 2026-1-1",
        "s:2026-1-1 took 12.4 ms",
    ]
    lines = invoke("all", "-t")
    assert lines[:4] == [
        "s:2025-2-1: 2025-2-1",
        "s:2025-2-1 took 12.4 ms",
        "s:2025-2-2: 2025-2-2",
        "s:2025-2-2 took 12.4 ms",
    ]
    assert len(lines) == 12
    # without option no time is printed
    assert invoke("run", "2026-1-1") == ["s:2026-1-1: 2026-1-1"]


def test_runner_exit_code_on_wrong_answer(monkeypatch):
    from advent_of_code_py.runner import create_app

    config_file.add_to_json(s="secret")
    cache_file.save_input_to_cache(2026, 1, "s", "input")
    # puzzle page of unsolved puzzle so answers are submitted
    monkeypatch.setattr(
        server_action.requests, "get", lambda *a, **k: FakeResponse(200, "<p></p>")
    )

    def fake_post(url, data, **kwargs):
        if data["answer"] == "good":
            return FakeResponse(200, "That's the right answer!")
        return FakeResponse(200, "That's not the right answer")

    monkeypatch.setattr(server_action.requests, "post", fake_post)
    # no cooldown between submissions in this test
    monkeypatch.setattr(cache_file, "SUBMISSION_COOLDOWN_SECONDS", 0)

    @submit(2026, 1, 1)
    def good(data):
        return "good"

    @submit(2026, 1, 2)
    def bad(data):
        return "bad"

    @solve(2026, 1, 2)
    def only_solve(data):
        return "bad"

    initializer = Initializer()
    initializer.add(good=good, bad=bad, only_solve=only_solve)
    app = create_app(initializer)
    runner = CliRunner()

    result = runner.invoke(app, ["run", "good", "only_solve"])
    assert result.exit_code == 0, result.output
    result = runner.invoke(app, ["run", "bad", "good"])
    # every function runs even after a wrong answer
    assert result.exit_code == 1
    assert "s:2026-1-2: bad ❌ That's not the right answer" in result.output
    assert "s:2026-1-1: good ✓" in result.output
    assert runner.invoke(app, ["all"]).exit_code == 1
    # custom input is never submitted so it never fails
    assert runner.invoke(app, ["run", "bad", "--input", "-"], input="x").exit_code == 0
    assert good("x")["_input"].correct is None


def test_status_json(monkeypatch):
    import json

    fake_server(monkeypatch)
    config_file.add_to_json(me="secret")
    result = CliRunner().invoke(cli.app, ["status", "-y", "2026", "--json"])
    assert result.exit_code == 0, result.output
    data = json.loads(result.stdout)
    assert data == [
        {
            "session": "me",
            "year": 2026,
            "stars": 3,
            "max_stars": 24,
            "days": {"1": 2, "2": 1, "3": 0} | {str(day): None for day in range(4, 13)},
        }
    ]


def test_config_list_and_check_json(monkeypatch):
    import json

    fake_server(monkeypatch)
    config_file.add_to_json(good="secret", old="expired_value_9876")
    result = CliRunner().invoke(cli.app, ["config", "check", "--json"])
    # exit code still shows invalid session
    assert result.exit_code == 1
    assert json.loads(result.stdout) == [
        {"name": "good", "valid": True, "user": "Tester", "error": None},
        {"name": "old", "valid": False, "user": None, "error": "invalid or expired"},
    ]
    result = CliRunner().invoke(cli.app, ["config", "list", "--json"])
    assert result.exit_code == 0
    entries = json.loads(result.stdout)
    assert [
        {key: entry[key] for key in ("name", "value", "valid", "user", "error")}
        for entry in entries
    ] == [
        {
            "name": "good",
            "value": "******",
            "valid": True,
            "user": "Tester",
            "error": None,
        },
        {
            "name": "old",
            "value": "********9876",
            "valid": False,
            "user": None,
            "error": "invalid or expired",
        },
    ]
    assert all(isinstance(entry["checked_at"], float) for entry in entries)
    assert "secret" not in result.stdout


def test_runner_json(solutions_package, monkeypatch):
    import json

    from advent_of_code_py.runner import create_app

    times = iter([0.0, 0.5] * 20)
    monkeypatch.setattr(puzzle.time, "perf_counter", lambda: next(times))
    app = create_app(Initializer.from_package(solutions_package))
    runner = CliRunner()

    result = runner.invoke(app, ["run", "2026-1-1", "2025-2-2", "--json"])
    assert result.exit_code == 0, result.output
    # stdout only has JSON, answer lines are printed to stderr
    assert json.loads(result.stdout) == [
        {
            "alias": "2026-1-1",
            "session": "s",
            "year": 2026,
            "day": 1,
            "part": 1,
            "answer": "2026-1-1",
            "duration": 0.5,
            "correct": None,
            "message": None,
        },
        {
            "alias": "2025-2-2",
            "session": "s",
            "year": 2025,
            "day": 2,
            "part": 2,
            "answer": "2025-2-2",
            "duration": 0.5,
            "correct": None,
            "message": None,
        },
    ]
    assert "s:2026-1-1: 2026-1-1" in result.stderr
    result = runner.invoke(app, ["all", "--json"])
    assert len(json.loads(result.stdout)) == 6
    result = runner.invoke(app, ["list", "--json"])
    assert json.loads(result.stdout)[0] == {
        "alias": "2025-2-1",
        "function": f"{solutions_package}.year_2025.day02.part_1",
        "status": "",
    }


def test_submission_history_keeps_every_attempt(monkeypatch):
    times = iter([100.0, 200.0, 300.0])
    monkeypatch.setattr(cache_file.time, "time", lambda: next(times))
    cache_file.save_submitted_answer(2026, 1, 1, "s", "5", "Your answer is too low")
    cache_file.save_submitted_answer(2026, 1, 1, "s", "9", "Your answer is too high")
    assert cache_file.correct_answer(2026, 1, 1, "s") is None
    cache_file.save_submitted_answer(2026, 1, 1, "s", "7", "Correct", correct=True)
    assert cache_file.correct_answer(2026, 1, 1, "s") == "7"
    assert cache_file.submissions(2026, 1, 1, "s") == [
        {"answer": "5", "message": "Your answer is too low", "time": 100.0},
        {"answer": "9", "message": "Your answer is too high", "time": 200.0},
        {"answer": "7", "message": "Correct", "time": 300.0},
    ]
    assert cache_file.last_submitted_answer_message(2026, 1, 1, "s", "9") == (
        "Your answer is too high"
    )


def test_known_correct_answer_answers_without_request():
    cache_file.save_correct_answer(2026, 1, 1, "s", "7")
    # network is disabled in tests so any request would fail
    assert server_action.submit_output(2026, 1, 1, "s", "7") == (
        server_action.CORRECT_ANSWER_MESSAGE
    )
    assert server_action.submit_output(2026, 1, 1, "s", "8") == (
        "Already solved with a different answer 7"
    )


def test_get_retries_transient_errors(monkeypatch):
    sleeps = []
    monkeypatch.setattr(server_action.time, "sleep", sleeps.append)
    responses = iter(
        [
            server_action.requests.ConnectionError("offline"),
            FakeResponse(503, "busy"),
            FakeResponse(200, "ok"),
        ]
    )

    def flaky_get(*args, **kwargs):
        response = next(responses)
        if isinstance(response, Exception):
            raise response
        return response

    monkeypatch.setattr(server_action.requests, "get", flaky_get)
    assert server_action._get("url", "secret").text == "ok"
    assert sleeps == [1.0, 2.0]


def test_get_does_not_retry_invalid_session_or_forever(monkeypatch):
    calls = []

    def get_500(*args, **kwargs):
        calls.append(1)
        return FakeResponse(500, "")

    monkeypatch.setattr(server_action.requests, "get", get_500)
    assert server_action._get("url", "secret").status_code == 500
    assert len(calls) == 1

    def always_offline(*args, **kwargs):
        calls.append(1)
        raise server_action.requests.ConnectionError("offline")

    monkeypatch.setattr(server_action.requests, "get", always_offline)
    with pytest.raises(server_action.requests.ConnectionError):
        server_action._get("url", "secret")
    assert len(calls) == 1 + server_action.RETRY_ATTEMPTS


def _grouped_initializer():
    @solve(2026, 1, 1, groups=["fast"])
    def day1_part1(data):
        return 1

    @solve(2026, 1, 2)
    def day1_part2(data):
        return 2

    @solve(2026, 10, 1, groups=["fast", "grid"])
    def day10_part1(data):
        return 3

    @solve(2025, 2, 1)
    def old(data):
        return 4

    initializer = Initializer()
    for puzzle_function in (day1_part1, day1_part2, day10_part1, old):
        initializer.add(
            **{
                f"{puzzle_function.year}-{puzzle_function.day}-{puzzle_function.part}": (
                    puzzle_function
                )
            }
        )
    initializer.add(manual=lambda data: "manual")
    return initializer


def test_resolve_built_in_groups():
    initializer = _grouped_initializer()
    assert initializer.resolve("2026-1-1") == ["2026-1-1"]
    assert initializer.resolve("2026") == ["2026-1-1", "2026-1-2", "2026-10-1"]
    assert initializer.resolve("2026-1") == ["2026-1-1", "2026-1-2"]
    assert initializer.resolve("manual") == ["manual"]
    for unknown in ("2024", "2026-3", "@missing", "nothing"):
        with pytest.raises(KeyError):
            initializer.resolve(unknown)


def test_resolve_custom_groups():
    initializer = _grouped_initializer()
    # from groups argument of decorator
    assert initializer.resolve("@fast") == ["2026-1-1", "2026-10-1"]
    # add_group can contain aliases, built-in groups and other custom groups
    initializer.add_group("@slow", "2025", "manual")
    initializer.add_group("everything", "@fast", "@slow", "2026-1")
    assert initializer.resolve("@everything") == [
        "2025-2-1",
        "2026-1-1",
        "2026-1-2",
        "2026-10-1",
        "manual",
    ]
    assert initializer.group_members() == {
        "@everything": ["2025-2-1", "2026-1-1", "2026-1-2", "2026-10-1", "manual"],
        "@fast": ["2026-1-1", "2026-10-1"],
        "@grid": ["2026-10-1"],
        "@slow": ["2025-2-1", "manual"],
    }
    initializer.add_group("loop", "@loop")
    with pytest.raises(KeyError, match="contains itself"):
        initializer.resolve("@loop")


def test_resolve_many_keeps_order_without_duplicates():
    initializer = _grouped_initializer()
    assert initializer.resolve_many(["2026-10-1", "@fast", "2025"]) == [
        "2026-10-1",
        "2026-1-1",
        "2025-2-1",
    ]
    with pytest.raises(KeyError):
        initializer.resolve_many(["2026-1-1", "missing"])


def test_runner_groups_and_list_status(solutions_package, capsys):
    import json

    from advent_of_code_py.runner import create_app

    initializer = Initializer.from_package(solutions_package)
    initializer.add_group("recent", "2026", "2025-10")
    app = create_app(initializer)
    runner = CliRunner()

    result = runner.invoke(app, ["run", "2025-10"])
    assert result.stdout.splitlines() == [
        "s:2025-10-1: 2025-10-1",
        "s:2025-10-2: 2025-10-2",
    ]
    result = runner.invoke(app, ["run", "@recent"])
    assert result.exit_code == 0
    assert len(result.stdout.splitlines()) == 4

    result = runner.invoke(app, ["groups", "--json"])
    groups = json.loads(result.stdout)
    assert groups["@recent"] == ["2025-10-1", "2025-10-2", "2026-1-1", "2026-1-2"]
    # year and day groups are created automatically
    assert groups["2025"] == ["2025-2-1", "2025-2-2", "2025-10-1", "2025-10-2"]
    assert groups["2026-1"] == ["2026-1-1", "2026-1-2"]
    assert "2025-10-1, 2025-10-2" in runner.invoke(app, ["groups"]).stdout

    # list status comes from cache without any request
    cache_file.save_correct_answer(2026, 1, 1, "s", "2026-1-1")
    result = runner.invoke(app, ["list", "2026"])
    assert result.stdout.splitlines() == [
        f"2026-1-1  ✓     -> {solutions_package}.year_2026.day01.part_1",
        f"2026-1-2        -> {solutions_package}.year_2026.day01.part_2",
    ]
    result = runner.invoke(
        app, ["list", "2026-1-1", "-s", "s", "-s", "other", "--json"]
    )
    assert json.loads(result.stdout)[0]["status"] == "1/2"
    assert runner.invoke(app, ["list", "@missing"]).exit_code == 2


def test_runner_no_submit_and_session(monkeypatch):
    from advent_of_code_py.runner import create_app

    config_file.add_to_json(s="secret")
    for session in ("s", "other"):
        cache_file.save_input_to_cache(2026, 1, session, f"input of {session}")

    @submit(2026, 1, 1)
    def part_1(data):
        return data

    initializer = Initializer()
    initializer.add(p1=part_1)
    app = create_app(initializer)
    # network is disabled in tests so submitting would fail
    result = CliRunner().invoke(app, ["run", "p1", "--no-submit"])
    assert result.exit_code == 0, result.output
    assert result.stdout == "s:2026-1-1: input of s\n"
    result = CliRunner().invoke(app, ["all", "--no-submit", "-s", "other"])
    assert result.exit_code == 0, result.output
    assert result.stdout == "other:2026-1-1: input of other\n"


def test_reporter_and_run_options():
    from advent_of_code_py import format_result, run_options, set_reporter

    received = []

    @submit(2026, 1, 1, sessions=["s"])
    def part_1(data):
        return 42

    cache_file.save_input_to_cache(2026, 1, "s", "input")
    previous = set_reporter(received.append)
    try:
        # submit disabled so no request is made
        with run_options(submit=False):
            results = part_1()
    finally:
        set_reporter(previous)
    assert received == [results["s"]]
    assert results["s"].correct is None
    assert format_result(results["s"]) == "s:2026-1-1: 42"
    assert (
        format_result(
            PuzzleResult(
                session="s",
                year=2026,
                day=1,
                part=1,
                answer="42",
                duration=0.1,
                correct=False,
                message="Your answer is too low",
            )
        )
        == "s:2026-1-1: 42 ❌ Your answer is too low"
    )
