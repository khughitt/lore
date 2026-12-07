"""Read regular pack files from disk or immutable Git objects."""
from dataclasses import dataclass
from functools import cache
from hashlib import sha1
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


def _path_kind(path, mode):
    if mode is None:
        return None
    if stat.S_ISREG(mode):
        return "file"
    if stat.S_ISDIR(mode):
        return "directory"
    raise PackError(f"{path}: only regular files and directories are supported")


@dataclass
class WorkingTree:
    root: Path

    def _mode(self, path):
        if not relative(path):
            raise PackError(f"{path}: expected a relative path")
        current = self.root
        try:
            for part in path.split("/"):
                current = current / part
                mode = current.lstat().st_mode
                _path_kind(current, mode)  # Refuse links in any component.
        except (FileNotFoundError, NotADirectoryError):
            return None
        except OSError as error:
            raise PackError(f"{path}: {error}") from error
        return mode

    def kind(self, path):
        return _path_kind(path, self._mode(path))

    def executable(self, path):
        mode = self._mode(path)
        return mode is not None and stat.S_ISREG(mode) and bool(mode & stat.S_IXUSR)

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

    def directories(self, prefix):
        directory = self.root / prefix
        if not directory.is_dir():
            return set()
        return {child.name for child in directory.iterdir() if child.is_dir()}

    def tree_id(self, prefix):
        # Hash raw working bytes, including untracked files, without touching an index.
        def object_id(kind, data):
            return sha1(kind + b" " + str(len(data)).encode() + b"\0" + data).digest()

        def tree(directory):
            entries = []
            for path in directory.iterdir():
                mode = path.lstat().st_mode
                name = os.fsencode(path.name)
                if stat.S_ISDIR(mode):
                    oid = tree(path)
                    if oid is None:  # Git does not track empty directories.
                        continue
                    git_mode, sort_key = b"40000", name + b"/"
                elif stat.S_ISREG(mode):
                    oid = object_id(b"blob", path.read_bytes())
                    git_mode = b"100755" if mode & stat.S_IXUSR else b"100644"
                    sort_key = name
                else:
                    raise PackError(f"{path}: expected a regular file or directory")
                entries.append((sort_key, git_mode + b" " + name + b"\0" + oid))
            if entries:
                return object_id(b"tree", b"".join(data for _, data in sorted(entries)))
            return None

        return tree(self.root / prefix).hex()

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
        self._mode = cache(self._mode)

    def _mode(self, path):
        if not relative(path):
            raise PackError(f"{path}: expected a relative path")
        raw = git(self.store, "ls-tree", "-z", "--full-tree", self.commit, "--", path)
        if raw:
            mode = int(raw.split(b" ", 1)[0], 8)
            _path_kind(path, mode)
            return mode
        # Git never traverses a symlink. Distinguish it from an absent child.
        parent, slash, _ = path.rpartition("/")
        if slash:
            self.kind(parent)
        return None

    def kind(self, path):
        return _path_kind(path, self._mode(path))

    def executable(self, path):
        return self._mode(path) == 0o100755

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

    def directories(self, prefix):
        raw = git(self.store, "ls-tree", "-dz", "--full-tree", "--name-only",
                  self.commit, "--", prefix + "/")
        return {os.fsdecode(path).rsplit("/", 1)[-1] for path in raw.split(b"\0") if path}

    def tree_id(self, prefix):
        return git(self.store, "rev-parse", "--verify", f"{self.commit}:{prefix}").decode().strip()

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

