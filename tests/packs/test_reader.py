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



def test_kinds_and_executable_modes_come_from_each_snapshot(tmp_path):
    root = init(tmp_path / "store")
    directory = root / "scripts"
    directory.mkdir()
    script = directory / "run"
    script.write_text("pass")
    script.chmod(0o755)
    link = root / "link"
    link.symlink_to("scripts")
    pin = at_commit(root, commit_all(root, "pin modes"))
    disk = working_tree(root)

    script.chmod(0o654)  # Group execute alone does not set Git's executable bit.
    for reader in (disk, pin):
        assert reader.kind("scripts") == "directory"
        assert reader.kind("scripts/run") == "file"
        assert reader.kind("scripts/missing") is None
        assert not reader.executable("scripts")
        for path in ("link", "link/run", "../scripts"):
            with pytest.raises(PackError):
                reader.kind(path)
    assert pin.executable("scripts/run")
    assert not disk.executable("scripts/run")

    script.unlink()
    script.mkdir()
    assert disk.kind("scripts/run") == "directory"
    assert pin.kind("scripts/run") == "file"
