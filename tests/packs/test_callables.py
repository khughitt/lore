"""Closed manifest declarations for pack-local transforms and tools."""
import pytest

from lore.packs._errors import PackError
from lore.packs._reader import working_tree
from .conftest import put


@pytest.fixture
def parse(tmp_path):
    from lore.packs._callables import parse_callables
    put(tmp_path, "pack/tools/run", "fixture").chmod(0o755)
    reader = working_tree(tmp_path)

    def declarations(**row):
        return parse_callables(reader, "pack", row, {"table": object()}, {"count-1"})

    return declarations


def transform(**changes):
    return {"description": "Count rows", "path": "tools/run", "needs": [], **changes}


def tool(**changes):
    return transform(reproducible=False, effects=[], **changes)


def test_transform_and_tool_signatures(parse):
    counts = transform(needs=["python3"], evidence=["count-1"],
                       inputs={"data": {"type": "table", "optional": True}},
                       outputs={"counts": {"type": "table", "description": "One count per group"}},
                       params={"limit": {"type": "integer", "description": "Row limit", "default": 0},
                               "label": {"type": "string", "description": "Group name"}})
    fetch = tool(repeat="unsafe")
    fetch["effects"] = [{"kind": "network", "target": "upstream", "when": "cache miss"}]
    transforms, tools = parse(transforms={"count": counts}, tools={"fetch": fetch})
    count, fetcher = transforms["count"], tools["fetch"]
    assert count.declaration == counts
    assert count.inputs["data"]["optional"] and count.outputs["counts"]["type"] == "table"
    assert count.params["limit"]["default"] == 0 and "default" not in count.params["label"]
    assert count.kind == "transform" and count.reproducible and count.effects == []
    assert fetcher.kind == "tool" and not fetcher.reproducible and fetcher.repeat == "unsafe"
    assert fetcher.effects[0]["when"] == "cache miss"
    assert parse() == ({}, {})


@pytest.mark.parametrize("changes,reason", [
    ({"path": "tools/../run"}, "tools/"),
    ({"path": "tools/absent"}, "tools/absent"),
    ({"needs": "python3"}, "needs"),
    ({"needs": ["../python3"]}, "needs"),
    ({"evidence": ["missing-1"]}, "missing-1"),
    ({"effects": []}, "effects"),
    ({"reproducible": True}, "reproducible"),
    ({"repeat": "safe"}, "repeat"),
    ({"wraps": {}}, "wraps"),
    ({"inputs": {"data": {"type": "missing"}}}, "missing"),
    ({"inputs": {"data": {"type": "table", "optional": 1}}}, "optional"),
    ({"outputs": {"data": {"type": "table", "optional": True}}}, "optional"),
    ({"outputs": {"Data": {"type": "table"}}}, "Data"),
    ({"inputs": {"out": {"type": "table"}}}, "out"),
    ({"params": {"versions": {"type": "boolean", "description": "Switch"}}}, "versions"),
    ({"inputs": {"data": {"type": "table"}}, "outputs": {"data": {"type": "table"}}}, "data"),
    ({"params": {"p": {"type": "number"}}}, "description"),
    ({"params": {"p": {"type": "boolean", "description": "Switch", "default": 1}}}, "default"),
    ({"params": {"p": {"type": "integer", "description": "Limit", "default": True}}}, "default"),
    ({"params": {"p": {"type": "number", "description": "Limit", "default": False}}}, "default"),
    ({"params": {"p": {"type": "string", "description": "Label", "default": "x\0y"}}}, "default"),
    ({"params": {"p": {"type": [], "description": "Limit"}}}, "type"),
    ({"params": {"p": {"type": "number", "description": "Limit", "min": 0}}}, "min"),
])
def test_transform_rejects_invalid_boundary(parse, changes, reason):
    with pytest.raises(PackError) as error:
        parse(transforms={"count": transform(**changes)})
    assert "count" in str(error.value) and reason in str(error.value)


@pytest.mark.parametrize("changes,reason", [
    ({"effects": {}, "repeat": "safe"}, "effects"),
    ({"effects": [{"kind": "reads", "target": "cache"}]}, "repeat"),
    ({"effects": [{"kind": "guessed", "target": "cache"}], "repeat": "safe"}, "kind"),
    ({"effects": [{"kind": "writes"}], "repeat": "unsafe"}, "target"),
    ({"effects": [{"kind": "network", "target": "upstream", "by": "script"}], "repeat": "safe"}, "by"),
    ({"effects": [{"kind": "network", "target": "upstream", "when": ""}], "repeat": "safe"}, "when"),
    ({"repeat": "sometimes"}, "repeat"),
    ({"reproducible": "no"}, "reproducible"),
    ({"reproducible": True}, "transform"),
])
def test_tool_requires_effect_and_reproducibility_claims(parse, changes, reason):
    with pytest.raises(PackError) as error:
        parse(tools={"fetch": tool() | changes})
    assert "fetch" in str(error.value) and reason in str(error.value)


def test_untyped_tool_explains_new_boundary(parse):
    with pytest.raises(PackError) as error:
        parse(tools={"old": {"description": "Old tool", "path": "tools/run"}})
    assert all(field in str(error.value) for field in ("old", "needs", "effects", "reproducible"))


def test_duplicate_callable_name_refused(parse):
    with pytest.raises(PackError, match="count"):
        parse(tools={"count": tool()}, transforms={"count": transform()})


def test_pack_loads_typed_transform_from_pin_after_working_mode_change(tmp_path):
    from lore.packs._pack import load_pack
    from lore.packs._reader import at_commit
    from .conftest import commit_all, init

    root = init(tmp_path / "store")
    pack_dir = root / "packs/widgets"
    put(pack_dir, "PACK.toml", '''name = "widgets"
description = "Count widgets"
builds = []
[types.counts]
description = "A count"
format = "text"
[transforms.count]
description = "Count rows"
path = "tools/run"
needs = []
[transforms.count.outputs.rows]
type = "counts"
''')
    put(pack_dir, "sources.toml", "")
    script = put(pack_dir, "tools/run", "fixture")
    script.chmod(0o755)
    commit = commit_all(root, "typed transform")
    disk = working_tree(root)
    assert load_pack(disk, "packs/widgets").transforms["count"].path == "tools/run"
    script.chmod(0o644)
    assert "count" in load_pack(at_commit(root, commit), "packs/widgets").transforms
    with pytest.raises(PackError, match="executable"):
        load_pack(disk, "packs/widgets")
