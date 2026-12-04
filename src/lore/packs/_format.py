"""Scalar and table types shared by the pack formats."""
import datetime
import re
import tomllib

from ._errors import PackError

NAME = re.compile(r"[a-z][a-z0-9-]*")
COMMIT = re.compile(r"[0-9a-f]{40}")


def toml(data, where):
    try:
        return tomllib.loads(data.decode("utf-8"))
    except (UnicodeError, ValueError) as error:
        raise PackError(f"{where}: {error}") from error


def string(value):
    return isinstance(value, str) and bool(value.strip())


def date(value):
    if not string(value) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def name(value):
    return isinstance(value, str) and NAME.fullmatch(value) is not None


def strings(value):
    return isinstance(value, list) and all(string(item) for item in value)

