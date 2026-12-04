"""Find the pack store and resolve Git identities within it."""
from pathlib import Path

from .. import _tasks
from .._configuration import ProfileError
from ._errors import PackError
from ._reader import git

STORE_PREFIX = "packs"


def git_root(path):
    return Path(git(path, "rev-parse", "--show-toplevel").decode().rstrip("\n"))


def locate(env, override):
    if override is not None:
        path = Path(override).resolve()
    else:
        try:
            row = _tasks.query(["resolve", STORE_PREFIX, "--json"], env)["results"][0]
        except ProfileError as error:
            raise PackError(f"{error}; register the pack store or pass --store PATH") from error
        if row["status"] != "resolved" or row["prefix"] != STORE_PREFIX:
            raise PackError("register the pack store or pass --store PATH")
        path = Path(row["root"]).resolve()
    if git_root(path) != path:
        raise PackError(f"{path}: expected the root of a git work tree")
    return path


def resolve_commit(store, rev):
    try:
        return git(store, "rev-parse", "--verify", "--end-of-options", f"{rev}^{{commit}}").decode().strip()
    except PackError as error:
        raise PackError(f"{store}: cannot resolve commit {rev}: {error}") from error


def tree_id(store, commit, path):
    return git(store, "rev-parse", "--verify", "--end-of-options", f"{commit}:{path}").decode().strip()

