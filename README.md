# Advent-of-code-py

[Advent of Code][advent_of_code_link] helper CLI and library for python projects.

> [!NOTE]
> This is an unofficial, community project. It is not affiliated with, endorsed by or supported by Advent of Code
> or its creator Eric Wastl. "Advent of Code" is used only to describe what this tool works with.
>
> Please use it respectfully: inputs and submission results are cached locally so they are requested only once,
> submissions are rate limited, and every request identifies this tool in its User-Agent. As asked in the
> [Advent of Code FAQ][advent_of_code_about_link], do not include puzzle text or your inputs in a public repository.

**Status & Info:**

|                    License                     |            Project Version             |
| :--------------------------------------------: | :------------------------------------: |
| [![License: MIT][license_badge]][license_link] | [![PyPI][project_badge]][project_link] |

## Installation

Requires Python 3.11 or newer.

Add advent-of-code-py to a project with [uv][uv_link]:

```bash
uv add advent-of-code-py
```

**OR** install only the CLI as a tool:

```bash
uv tool install advent-of-code-py
```

**OR** use pip:

```bash
pip install advent-of-code-py
```

This installs the `aocpy` command and the `advent_of_code_py` library.

## Usage

### Session configuration

advent-of-code-py needs your session cookie. You can get it from your browser's cookies while logged in
to the Advent of Code website. Add it to the config with a name of your choice:

```bash
aocpy config add <session-name> <session-value>
```

You can add multiple sessions. The config file is created only readable by your user as it contains secrets.
Session names starting with `_` are reserved.

```bash
aocpy config list                # list sessions with masked value and user, e.g. default = ********de28 (name)
aocpy config check [<name>...]   # check session is valid, e.g. "default: valid (logged in as ...)"
aocpy config rename <old> <new>  # rename a session and move its cache folder
aocpy config remove <name>       # remove a session
```

Session cookies expire after some time. `config check` checks all sessions by default and exits with code 1 if any
session is invalid, expired or could not be checked.

Instead of config you can set `AOC_SESSION` environment variable (useful for CI or a new machine). It is used as
session `_env` when config does not have any session, and can always be selected with `-s _env`:

```bash
AOC_SESSION=<session-value> aocpy download
```

### CLI

```bash
# download input of latest unlocked puzzle for all sessions
aocpy download

# download specific years, days and sessions (options can be repeated)
aocpy download -y 2024 -d 1 -d 2 -s <session-name>

# print location of cache folder
aocpy cache path

# delete cached input and submission history (defaults to everything in cache folder)
# lists what will be deleted and asks for confirmation, use --yes to skip it
aocpy cache clear -y 2024 -d 1 -s <session-name>

# show stars of every day (defaults to latest year and all sessions)
aocpy status -y 2026 -s <session-name>
```

`status` output looks like:

```
default 2026: 3/24 stars
  day  1  ★★
  day  2  ★☆
  day  3  locked
```

From 2025 onward Advent of Code has 12 puzzles per year instead of 25.

`cache clear` deletes cached input and submission history. Submission history is used to avoid submitting an
already known wrong answer again, so it asks for confirmation.

### Library

Use the `solve` or `submit` decorator on a function which takes puzzle input as a string and returns the answer.

```python
import advent_of_code_py


@advent_of_code_py.submit(2018, 3, 1, session_list=["<session-name>"])
def puzzle_2018_3_1(data):
    # do some calculation with data and return final output
    return final_output


@advent_of_code_py.solve(2018, 3, 2)
def puzzle_2018_3_2(data):
    return final_output
```

Call the decorated function to run it:

```python
puzzle_2018_3_1()
```

When called without arguments the input of each session is downloaded (and cached) and the function runs once per
session. If `session_list` is not provided all sessions present in the config are used.

- `solve` prints the answer.
- `submit` submits the answer to the Advent of Code server and prints whether it was correct. Already submitted
  answers are not submitted again and a submission within one minute of the previous one is blocked.

You can also pass input directly, e.g. for the puzzle's example input:

```python
puzzle_2018_3_2("example input")
```

Custom input runs once and its answer is only printed, labelled as `_input`. It is never submitted, even for a
function decorated with `submit`.

The call returns a dictionary of session name to answer. If the function returns `None` nothing is printed or
submitted for that session.

### Creating a CLI for solutions

Use the `Initializer` and `advent_runner` to create a CLI for your solutions, so you can run them without
modifying python files every time.

`Initializer.from_package` imports a package with all of its sub packages and registers every function decorated with
`solve` or `submit` as `<year>-<day>-<part>`:

```python
@advent_of_code_py.advent_runner
def main_cli():
    return advent_of_code_py.Initializer.from_package("my_package")
```

For example with a package like

```
my_package/
    cli.py
    year_2026/
        day01.py   # part_1 decorated with solve(2026, 1, 1), part_2 with solve(2026, 1, 2)
```

new solution files are picked up automatically. Two functions for same year, day and part raise an error.

Functions can also be registered manually with an alias. Both ways can be combined:

```python
@advent_of_code_py.advent_runner
def main_cli():
    initializer = advent_of_code_py.Initializer()
    initializer.add_package("my_package")
    initializer.add(p_3_1=puzzle_2018_3_1)
    return initializer
```

Set `main_cli` as a script entry point in your `pyproject.toml`:

```toml
[project.scripts]
aoc = "my_package.cli:main_cli"
```

Then:

```bash
aoc list                                 # list all functions and their alias
aoc run 2026-1-1                         # run 2026 day 1 part 1
aoc run 2026-1-1 2026-1-2                # run multiple functions
aoc run 2026-1-1 --input example.txt     # run with custom input, answer is never submitted
aoc all                                  # run all functions
```

## Development

```bash
uv sync
uv run ruff check .
uv run ruff format --check .
uv run pytest
uv run nox   # run checks against all supported Python versions
```

[advent_of_code_link]: https://adventofcode.com
[advent_of_code_about_link]: https://adventofcode.com/about
[uv_link]: https://docs.astral.sh/uv/
[license_badge]: https://img.shields.io/github/license/iamsauravsharma/advent-of-code-py.svg?style=for-the-badge
[license_link]: LICENSE
[project_badge]: https://img.shields.io/pypi/v/advent-of-code-py?style=for-the-badge&color=blue&logo=python
[project_link]: https://pypi.org/project/advent-of-code-py
