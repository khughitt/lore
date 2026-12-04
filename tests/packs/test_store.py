import pytest

from lore.packs._errors import PackError
from lore.packs._store import locate, resolve_commit
from .conftest import GIT_ENV, git, make_store, put


def test_override_and_head(tmp_path):
    store = make_store(tmp_path / "store")
    assert locate(GIT_ENV, str(store)) == store
    assert resolve_commit(store, "HEAD") == git(store, "rev-parse", "HEAD")
    with pytest.raises(PackError, match="git"):
        locate(GIT_ENV, str(tmp_path))


def test_missing_store(tmp_path):
    binary = put(tmp_path, "bin/tasks", "#!/bin/sh\necho 'unregistered' >&2\nexit 1\n")
    binary.chmod(0o755)
    with pytest.raises(PackError, match="register.*--store"):
        locate(dict(GIT_ENV, PATH=str(binary.parent)), None)

