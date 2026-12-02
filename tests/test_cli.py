from typer.testing import CliRunner

from advent_of_code_py import cli


def test_cli_main():
    runner = CliRunner()
    result = runner.invoke(cli.app, ["--help"])
    assert result.exit_code == 0


def test_cli_config():
    runner = CliRunner()
    result = runner.invoke(cli.config.app, ["--help"])
    assert result.exit_code == 0
