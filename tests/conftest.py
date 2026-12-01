import pytest

from advent_of_code_py import cache_file, config_file


@pytest.fixture(autouse=True)
def isolated_dirs(tmp_path, monkeypatch):
    """Point cache and config directory to a temporary location"""
    monkeypatch.setattr(
        cache_file, "user_cache_dir", lambda appname: str(tmp_path / "cache")
    )
    monkeypatch.setattr(config_file, "user_config_dir", lambda: str(tmp_path / "cfg"))
    return tmp_path
