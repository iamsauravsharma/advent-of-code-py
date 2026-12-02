"""Module to perform config file related operation"""

import json
import os
from pathlib import Path

from platformdirs import user_config_dir

CONFIG_FILE_NAME = "aoc-config.json"
# config file contains secrets so it is only readable and writable by user
CONFIG_FILE_MODE = 0o600
# number of last characters of session value shown when value is masked
VISIBLE_SESSION_CHARACTERS = 4
# session names starting with this prefix are reserved for internal use
RESERVED_SESSION_PREFIX = "_"
# label used when puzzle is solved with custom input instead of a session
CUSTOM_INPUT_SESSION = f"{RESERVED_SESSION_PREFIX}input"
# environment variable with session value. Used as session ENV_SESSION when config
# does not have any session, or when ENV_SESSION is selected explicitly
ENV_SESSION_VARIABLE = "AOC_SESSION"
ENV_SESSION = f"{RESERVED_SESSION_PREFIX}env"
NO_SESSION_MESSAGE = (
    "No session configured. Add one with "
    "`advent-of-code-py config add <name> <value>` "
    f"or set {ENV_SESSION_VARIABLE} environment variable"
)


class SessionNotFoundError(Exception):
    """Raised when a session is not present in the config file"""


class ReservedSessionNameError(ValueError):
    """Raised when trying to add a session with a reserved name"""


class SessionExistsError(ValueError):
    """Raised when a session with same name is already present"""


class Data:
    """Class to store data about a config file of advent-of-code"""

    def __init__(self, **kwargs: str):
        """Initialize Data class"""
        self.session_list: dict[str, str] = kwargs

    def to_json(self) -> str:
        """Convert Data to JSON type"""
        return json.dumps({"session_list": self.session_list}, indent=4, sort_keys=True)

    @classmethod
    def from_json(cls, json_str: str):
        """Create Data type from JSON"""
        if not json_str.strip():
            return cls()
        json_dict = json.loads(json_str)
        return cls(**(json_dict.get("session_list") or {}))

    def add_session(self, **kwargs: str):
        """Add new session or update session in a config file Data type."""
        for name in kwargs:
            if name.startswith(RESERVED_SESSION_PREFIX):
                raise ReservedSessionNameError(
                    f"Session name {name!r} is reserved. Names starting with "
                    f"{RESERVED_SESSION_PREFIX!r} are reserved"
                )
        self.session_list.update(kwargs)

    def rename_session(self, old: str, new: str):
        """Rename session keeping its value"""
        if old not in self.session_list:
            raise SessionNotFoundError(f"Value with name {old} not found over config")
        if new in self.session_list:
            raise SessionExistsError(f"Session with name {new!r} already exists")
        # add first so invalid new name raises before old session is removed
        self.add_session(**{new: self.session_list[old]})
        del self.session_list[old]

    def delete_session(self, session: str):
        """Delete Session from config files"""
        try:
            self.session_list.pop(session)
        except KeyError as err:
            raise SessionNotFoundError(
                f"Value with name {session} not found over config"
            ) from err


def read_json_file(config_file: Path) -> Data:
    """Read JSON file to return Data type"""
    if not config_file.exists():
        return Data()
    return Data.from_json(config_file.read_text())


def write_json_file(config_file: Path, data: Data):
    """Write Data to JSON file. File is only readable by the user as it has secrets"""
    config_file.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(config_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, CONFIG_FILE_MODE)
    with os.fdopen(fd, "w") as opened_file:
        opened_file.write(data.to_json())
    os.chmod(config_file, CONFIG_FILE_MODE)


def config_file_path() -> Path:
    """Get Config file location"""
    return Path(user_config_dir()) / CONFIG_FILE_NAME


def add_to_json(**kwargs: str):
    """Add new session to json config file"""
    config_file = config_file_path()
    data = read_json_file(config_file)
    data.add_session(**kwargs)
    write_json_file(config_file, data)


def delete_from_json(session: str):
    """Delete session from JSON config file"""
    config_file = config_file_path()
    data = read_json_file(config_file)
    data.delete_session(session)
    write_json_file(config_file, data)


def mask_session_value(value: str) -> str:
    """Hide session value except last few characters to identify it"""
    if len(value) <= 2 * VISIBLE_SESSION_CHARACTERS:
        return "*" * len(value)
    return "*" * 8 + value[-VISIBLE_SESSION_CHARACTERS:]


def env_session_value() -> str | None:
    """Return session value from AOC_SESSION environment variable if it is set"""
    return os.environ.get(ENV_SESSION_VARIABLE, "").strip() or None


def get_session_value(session_name: str) -> str:
    """
    Return session name value from JSON config file. ENV_SESSION returns value of
    AOC_SESSION environment variable
    """
    if session_name == ENV_SESSION:
        session_value = env_session_value()
        if session_value is None:
            raise SessionNotFoundError(
                f"{ENV_SESSION_VARIABLE} environment variable is not set"
            )
        return session_value
    session_value = read_json_file(config_file_path()).session_list.get(session_name)
    if session_value is None:
        raise SessionNotFoundError(f"{session_name} key is not present in config file")
    return session_value


def get_all_session() -> list[str]:
    """
    Return all session name present in config. If config does not have any session
    then ENV_SESSION is returned when AOC_SESSION environment variable is set
    """
    sessions = list(read_json_file(config_file_path()).session_list)
    if not sessions and env_session_value() is not None:
        return [ENV_SESSION]
    return sessions


def rename_in_json(old: str, new: str):
    """
    Rename session in JSON config file. Config is not changed if old session is
    missing, new session already exists or new name is reserved
    """
    config_file = config_file_path()
    data = read_json_file(config_file)
    data.rename_session(old, new)
    write_json_file(config_file, data)
