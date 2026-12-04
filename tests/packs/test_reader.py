import pytest

from lore.packs._errors import PackError
from lore.packs._reader import at_commit, working_tree
from .conftest import commit_all, init, write_pack


def test_readers(tmp_path):
    root = init(tmp_path / "store")
    base = write_pack(root)
    commit = commit_all(root, "fixture")
    pinned, working = at_commit(root, commit), working_tree(root)
    assert pinned.list("packs/widgets") == working.list("packs/widgets")
    (base / "PACK.toml").write_text("edited")
    assert b'widgets' in pinned.read("packs/widgets/PACK.toml")
    for reader in [pinned, working]:
        with pytest.raises(PackError, match="absent"):
            reader.read("absent")

