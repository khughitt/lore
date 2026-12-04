import pytest

from lore.packs._errors import PackError
from lore.packs._pack import load_pack
from lore.packs._reader import working_tree
from .conftest import write_pack


def test_valid_pack(tmp_path):
    write_pack(tmp_path)
    pack = load_pack(working_tree(tmp_path), "packs/widgets")
    assert pack.name == "widgets" and list(pack.skills) == ["widget-qa"] and list(pack.tools) == ["count-widgets"]


@pytest.mark.parametrize("path,old,new,reason", [
    ("knowledge/measuring.md","means","medians","digest"),
    ("sources.toml","runs/7","runs/8","digest"),
    ("knowledge/measuring.md","person:alex","agent/model","person:"),
    ("knowledge/measuring.md","exercised: lab-run-7","exercised: manual","analysis"),
    ("knowledge/measuring.md","src: smith2001","src: missing","missing"),
    ("PACK.toml","tools/count","../outside","tools/"),
    ("PACK.toml","widget-qa","another","SKILL.md"),
    ("builds/quick/BUILD.toml","strategy=","unknown=","strategy"),
    ("builds/quick/BUILD.toml",'read=["smith2001"]','read=["manual"]',"notes/manual.md"),
])
def test_diagnostic(tmp_path, path, old, new, reason):
    base = write_pack(tmp_path)
    target = base / path
    target.write_text(target.read_text().replace(old, new))
    with pytest.raises(PackError, match=reason):
        load_pack(working_tree(tmp_path), "packs/widgets")


def test_cross_topic_duplicates_and_other_faults(tmp_path):
    base = write_pack(tmp_path)
    (base / "knowledge/second.md").write_bytes((base / "knowledge/measuring.md").read_bytes())
    (base / "tools/count").unlink()
    with pytest.raises(PackError) as caught:
        load_pack(working_tree(tmp_path), "packs/widgets")
    assert "duplicate" in str(caught.value) and "tools/count" in str(caught.value)

