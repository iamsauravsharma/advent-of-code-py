import pytest

from advent_of_code_py import cache_file, config_file, server_action


@pytest.fixture(autouse=True)
def isolated_dirs(tmp_path, monkeypatch):
    """Point cache and config directory to a temporary location"""
    monkeypatch.setattr(
        cache_file, "user_cache_dir", lambda appname: str(tmp_path / "cache")
    )
    monkeypatch.setattr(config_file, "user_config_dir", lambda: str(tmp_path / "cfg"))
    # session from developer environment must not leak into tests
    monkeypatch.delenv(config_file.ENV_SESSION_VARIABLE, raising=False)
    return tmp_path


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Fail on any real request. Tests which need server response patch it"""

    def blocked(*args, **kwargs):
        raise RuntimeError("network access is disabled in tests")

    monkeypatch.setattr(server_action.requests, "get", blocked)
    monkeypatch.setattr(server_action.requests, "post", blocked)
    # retry backoff must not slow tests down
    monkeypatch.setattr(server_action.time, "sleep", lambda seconds: None)
