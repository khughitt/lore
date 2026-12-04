"""Materialize immutable regular blobs and repair the per-tree export cache."""
import fcntl
import hashlib
import os
from pathlib import Path
import stat
import sys
import tempfile

from ._errors import PackError
from ._reader import at_commit, git


def _matches(root, expected):
    if root.is_symlink() or not root.is_dir():
        return False
    seen = set()
    parents = {parent.as_posix() for name in expected for parent in Path(name).parents}
    def fail(error):
        raise error
    for directory, dirs, names in os.walk(root, onerror=fail):
        for child in dirs:
            path = Path(directory) / child
            if path.is_symlink() or path.relative_to(root).as_posix() not in parents:
                return False
        for name in names:
            path = Path(directory) / name
            key = path.relative_to(root).as_posix()
            entry = expected.get(key)
            mode = path.lstat().st_mode
            if not entry or not stat.S_ISREG(mode) or bool(mode & stat.S_IXUSR) != (entry.mode == "100755"):
                return False
            raw = path.read_bytes()
            oid = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
            if entry.oid != oid:
                return False
            seen.add(key)
    return seen == expected.keys()


def export_pack(store, pinned, cache):
    prefix = f"packs/{pinned.name}"
    entries = at_commit(store, pinned.commit).entries(prefix)
    expected = {path.removeprefix(prefix + "/"): entry for path, entry in entries.items()}
    target = cache / pinned.tree
    cache.mkdir(parents=True, exist_ok=True)
    with (cache / f".{pinned.tree}.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            if _matches(target, expected):
                return target
        except (PermissionError, FileNotFoundError):
            # A damaged cache is replaceable. Staging still requires readable pinned blobs.
            pass
        with tempfile.TemporaryDirectory(dir=cache, prefix=".export-") as staging:
            staged = Path(staging) / "new"
            staged.mkdir()
            for name, entry in expected.items():
                path = staged / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(git(store, "cat-file", "blob", entry.oid))
                path.chmod(0o755 if entry.mode == "100755" else 0o644)
            if not _matches(staged, expected):
                raise PackError(f"{target}: staged export differs from the pin")
            replaced = os.path.lexists(target)
            if replaced:
                target.rename(Path(staging) / "old")
            staged.rename(target)
            if replaced:
                print(f"lore specialist: replaced incomplete or edited export {target}", file=sys.stderr)
    return target

