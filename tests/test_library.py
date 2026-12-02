import datetime
import pathlib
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
    # custom input runs once and is labelled as custom input
    assert part_1("custom") == {"_input": "CUSTOM"}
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

    assert nothing() == {}
    assert posted == []

    @submit(2020, 1, 1)
    def answer(data):
        return 42

    assert answer() == {"s": "42"}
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
    @solve(2020, 1, 1, session_list=["s"])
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

    assert part_1("abc") == {"_input": "3"}
    with pytest.raises(config_file.SessionNotFoundError):
        part_1()

    @submit(2020, 1, 1)
    def part_2(data):
        return 1

    # custom input is never submitted so it does not need a session. Any request
    # would fail as network is disabled in tests
    assert part_2("abc") == {"_input": "1"}
    with pytest.raises(config_file.SessionNotFoundError):
        part_2()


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

    cache_file.save_input_to_cache(2020, 1, "s", "x")

    @submit(2020, 1, part)
    def solution(data):
        return answer

    solution()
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


def _write_package(root, name, files):
    for relative_path, content in files.items():
        path = root / name / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)


SOLUTION_FILE = """
from advent_of_code_py import solve


@solve({year}, {day}, 1, session_list=["s"])
def part_1(data):
    return "{year}-{day}-1"


@solve({year}, {day}, 2, session_list=["s"])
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
    assert initializer.run("2026-1-1") == {"s": "2026-1-1"}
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


def test_config_list_masks_value_and_shows_user(monkeypatch):
    secret = "53616c7465645f5fabcdef"
    fake_server(monkeypatch, valid_sessions=(secret,))
    config_file.add_to_json(me=secret, longer="expired_value_9876")
    result = CliRunner().invoke(cli.main, ["config", "list"])
    assert result.exit_code == 0
    assert secret not in result.output
    assert result.output.splitlines() == [
        "longer = ********9876 (invalid or expired)",
        "me     = ********cdef (Tester)",
    ]


def test_config_list_offline(monkeypatch):
    def failing_get(*args, **kwargs):
        raise server_action.requests.ConnectionError("offline")

    monkeypatch.setattr(server_action.requests, "get", failing_get)
    config_file.add_to_json(me="53616c7465645f5fabcdef")
    result = CliRunner().invoke(cli.main, ["config", "list"])
    assert result.exit_code == 0
    assert result.output == "me = ********cdef (could not check (ConnectionError))\n"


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
    code, out = invoke("run", "2026-1-1", "2026-1")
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
    assert part_1("example") == {"_input": "7"}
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
    result = CliRunner().invoke(cli.main, ["status", "-y", "2026"])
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
    result = CliRunner().invoke(cli.main, ["status"])
    assert result.exit_code == 1
    assert "No session configured" in result.output
    config_file.add_to_json(me="expired")
    result = CliRunner().invoke(cli.main, ["status", "-y", "2026"])
    assert result.exit_code == 1
    assert "Failed to fetch status of 2026" in result.output


def test_config_check(monkeypatch):
    fake_server(monkeypatch)
    config_file.add_to_json(good="secret", old="expired")
    result = CliRunner().invoke(cli.main, ["config", "check", "good"])
    assert result.exit_code == 0
    assert result.output == "good: valid (logged in as Tester)\n"
    result = CliRunner().invoke(cli.main, ["config", "check"])
    assert result.exit_code == 1
    assert result.output.splitlines() == [
        "good: valid (logged in as Tester)",
        "old: invalid or expired",
    ]
    result = CliRunner().invoke(cli.main, ["config", "check", "missing"])
    assert result.exit_code == 2


def test_config_check_network_error(monkeypatch):
    def failing_get(*args, **kwargs):
        raise server_action.requests.ConnectionError("offline")

    monkeypatch.setattr(server_action.requests, "get", failing_get)
    config_file.add_to_json(good="secret")
    result = CliRunner().invoke(cli.main, ["config", "check"])
    assert result.exit_code == 1
    assert result.output == "good: could not check (ConnectionError)\n"


def test_config_rename_moves_cache():
    config_file.add_to_json(old="secret", other="value")
    cache_file.save_input_to_cache(2026, 1, "old", "input")
    result = CliRunner().invoke(cli.main, ["config", "rename", "old", "new"])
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
    result = CliRunner().invoke(cli.main, ["config", "rename", *args])
    assert result.exit_code == 2
    assert hint in result.output
    assert config_file.get_all_session() == ["old", "other"]


def test_config_rename_cache_conflict():
    config_file.add_to_json(old="secret")
    cache_file.save_input_to_cache(2026, 1, "old", "old input")
    cache_file.save_input_to_cache(2026, 1, "new", "leftover input")
    result = CliRunner().invoke(cli.main, ["config", "rename", "old", "new"])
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

    assert part_1() == {"_env": "input of env-secret"}
    assert cache_file.input_data_is_downloaded(2026, 1, "_env")


def test_no_session_message_mentions_env(capsys):
    result = CliRunner().invoke(cli.main, ["status"])
    assert result.exit_code == 1
    assert "AOC_SESSION" in result.output


def test_cache_path():
    result = CliRunner().invoke(cli.main, ["cache", "path"])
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
        cli.main, ["cache", "clear", "-y", "2026", "-s", "a", "--yes"]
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
    result = CliRunner().invoke(cli.main, ["cache", "clear", "--yes"])
    assert result.exit_code == 0
    assert result.output.splitlines()[-1] == "Cleared cache of 5 day(s)"
    assert list(cache_file.cache_root().iterdir()) == []


def test_cache_clear_asks_confirmation():
    _fill_cache()
    result = CliRunner().invoke(cli.main, ["cache", "clear", "-d", "1"], input="n\n")
    assert result.exit_code == 1
    assert "Aborted" in result.output
    assert cache_file.input_data_is_downloaded(2026, 1, "a")
    result = CliRunner().invoke(cli.main, ["cache", "clear", "-d", "1"], input="y\n")
    assert result.exit_code == 0
    assert not cache_file.input_data_is_downloaded(2026, 1, "a")
    assert not cache_file.input_data_is_downloaded(2025, 1, "a")
    assert cache_file.input_data_is_downloaded(2026, 2, "a")


def test_cache_clear_nothing():
    result = CliRunner().invoke(cli.main, ["cache", "clear", "-y", "2015"])
    assert result.exit_code == 0
    assert result.output == "Nothing to clear\n"
