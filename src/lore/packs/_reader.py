"""Read regular pack files from disk or immutable Git objects."""
from dataclasses import dataclass
from functools import cache
import os
from pathlib import Path
import stat
import subprocess

from ._errors import PackError


def git(root, *args):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    # Keep explicit isolation for fixtures and ignore local replacement objects for pins.
    for key in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM"):
        if key in os.environ:
            env[key] = os.environ[key]
    result = subprocess.run(["git", "--no-replace-objects", "--literal-pathspecs", "-C", root, *args],
                            capture_output=True, env=env)
    if result.returncode:
        raise PackError(f"{root}: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def relative(path):
    return bool(path) and all(part not in ("", ".", "..") for part in path.split("/")) and "\0" not in path


@dataclass
class WorkingTree:
    root: Path

    def read(self, path):
        if not relative(path):
            raise PackError(f"{path}: expected a relative file path")
        try:
            target = self.root / path
            if target.resolve() != target or not target.is_file():
                raise PackError(f"{target}: expected a regular file")
            return target.read_bytes()
        except OSError as error:
            raise PackError(f"{path}: {error}") from error

    def list(self, prefix):
        if not relative(prefix):
            raise PackError(f"{prefix}: invalid directory path")
        base = self.root / prefix
        if base.resolve() != base:
            raise PackError(f"{base}: symbolic link in pack path")
        if not base.exists():
            return []
        files = []
        def fail(error):
            raise PackError(str(error))
        for directory, dirs, names in os.walk(base, onerror=fail):
            for child in dirs + names:
                path = Path(directory) / child
                mode = path.lstat().st_mode
                if stat.S_ISREG(mode):
                    files.append(path.relative_to(self.root).as_posix())
                elif not stat.S_ISDIR(mode):
                    raise PackError(f"{path}: only regular files and directories are supported")
        return sorted(files)


@dataclass(frozen=True)
class GitEntry:
    mode: str
    oid: str


class CommitReader:
    def __init__(self, store, commit):
        self.store, self.commit = store, commit
        self.entries = cache(self._entries)

    def _entries(self, prefix):
        result = {}
        raw = git(self.store, "ls-tree", "-rz", "--full-tree", self.commit, "--", prefix)
        for row in raw.split(b"\0")[:-1]:
            meta, path = row.split(b"\t", 1)
            mode, _, oid = meta.decode().split()
            try:
                path = path.decode()
            except UnicodeError as error:
                raise PackError(f"{prefix}: non-UTF-8 file name") from error
            if mode not in ("100644", "100755") or not relative(path):
                raise PackError(f"{path}: only regular files and directories are supported")
            result[path] = GitEntry(mode, oid)
        return result

    def list(self, prefix):
        return sorted(self.entries(prefix))

    def read(self, path):
        if not relative(path) or path not in self.entries(path):
            raise PackError(f"{self.store}@{self.commit}: missing file {path}")
        return git(self.store, "cat-file", "blob", self.entries(path)[path].oid)


def working_tree(root):
    return WorkingTree(Path(root).resolve())


def at_commit(store, commit):
    return CommitReader(store, commit)

