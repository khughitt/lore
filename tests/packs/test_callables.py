"""Closed manifest declarations for pack-local transforms and tools."""
import pytest

from lore.packs._errors import PackError
from lore.packs._reader import working_tree
from lore.packs._sources import Source
from .conftest import put


SOURCES = {
    "bioc-affy": Source("bioc-affy", "software", "affy", {"package": "affy", "version": "1.92.0", "document": "vignette"}),
    "bioc-aqm": Source("bioc-aqm", "software", "arrayQualityMetrics",
                       {"package": "arrayQualityMetrics", "version": "3.70.0", "document": "vignette"}),
    "paper": Source("paper", "publication", "Paper", {"doi": "10.1000/p"}),
}


@pytest.fixture
def parse(tmp_path):
    from lore.packs._callables import parse_callables
    put(tmp_path, "pack/tools/run", "fixture").chmod(0o755)
    reader = working_tree(tmp_path)

    def declarations(**row):
        return parse_callables(reader, "pack", row, {"table": object(), "dir": object()}, {"count-1"}, SOURCES)

    return declarations


def transform(**changes):
    return {"description": "Count rows", "path": "tools/run", "needs": [], **changes}


def tool(**changes):
    return transform(**({"reproducible": False, "effects": []} | changes))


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
    ({"environment_recipe": 42}, "environment_recipe"),
    ({"environment_recipe": "tools"}, "environment_recipe"),
    ({"environment_recipe": "absent.lock"}, "environment_recipe"),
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


def test_wraps_on_tool_and_transform_with_effect_attribution(parse):
    qc = tool(
        needs=["Rscript"],
        repeat="safe",
        inputs={"arrays": {"type": "dir"}, "samples": {"type": "table"}},
        params={"group": {"type": "string", "description": "Grouping column", "default": "group"}},
        outputs={"report": {"type": "dir"}},
        wraps=[
            {"step": "read", "library": "bioc-affy", "call": "affy::ReadAffy",
             "takes": {"celfile.path": "arrays", "phenoData": "samples"}},
            {"step": "render", "library": "bioc-aqm", "call": "arrayQualityMetrics::arrayQualityMetrics",
             "takes": {"expressionset": "read", "outdir": "report", "intgroup": "group"},
             "fixes": {"do.logtransform": "TRUE", "force": "FALSE"}},
        ],
        effects=[
            {"kind": "writes", "target": "R temp directory", "by": "render"},
            {"kind": "reads", "target": "local config", "when": "fallback", "by": "script"},
        ],
    )
    norm = transform(
        needs=["Rscript"],
        inputs={"arrays": {"type": "dir"}},
        outputs={"matrix": {"type": "table"}},
        wraps=[
            {"step": "read", "library": "bioc-affy", "call": "affy::ReadAffy",
             "takes": {"celfile.path": "arrays"}, "output": "matrix"},
        ],
    )
    transforms, tools = parse(transforms={"norm": norm}, tools={"qc-report": qc})
    assert len(tools["qc-report"].wraps) == 2
    assert tools["qc-report"].effects[0]["by"] == "render"
    assert tools["qc-report"].effects[1]["by"] == "script"
    assert transforms["norm"].wraps[0]["output"] == "matrix"


@pytest.mark.parametrize("wraps,reason", [
    ([], "wraps"),
    (["not-a-table"], "wraps"),
    ([{"step": "read", "library": "bioc-affy"}], "call"),
    ([{"step": "read", "library": "bioc-affy", "call": "f", "extra": "x"}], "extra"),
    ([{"step": "Read", "library": "bioc-affy", "call": "f", "output": "report"}], "step"),
    ([{"step": "script", "library": "bioc-affy", "call": "f", "output": "report"}], "step"),
    ([{"step": "out", "library": "bioc-affy", "call": "f", "output": "report"}], "step"),
    ([{"step": "versions", "library": "bioc-affy", "call": "f", "output": "report"}], "step"),
    ([{"step": "arrays", "library": "bioc-affy", "call": "f", "output": "report"}], "step"),
    ([{"step": "read", "library": "bioc-affy", "call": "f"},
      {"step": "read", "library": "bioc-aqm", "call": "g", "output": "report"}], "read"),
    ([{"step": "read", "library": "missing", "call": "f", "output": "report"}], "missing"),
    ([{"step": "read", "library": "paper", "call": "f", "output": "report"}], "software"),
    ([{"step": "read", "library": "bioc-affy", "call": "   ", "output": "report"}], "call"),
    ([{"step": "read", "library": "bioc-affy", "call": "f", "takes": "arrays", "output": "report"}], "takes"),
    ([{"step": "read", "library": "bioc-affy", "call": "f", "takes": {"": "arrays"}, "output": "report"}], "takes"),
    ([{"step": "read", "library": "bioc-affy", "call": "f", "takes": {"x": "unknown"}, "output": "report"}], "unknown"),
    ([{"step": "read", "library": "bioc-affy", "call": "f", "takes": {"x": "read"}, "output": "report"}], "read"),
    ([{"step": "read", "library": "bioc-affy", "call": "f", "takes": {"x": "later"}},
      {"step": "later", "library": "bioc-aqm", "call": "g", "output": "report"}], "later"),
    ([{"step": "read", "library": "bioc-affy", "call": "f", "fixes": "TRUE", "output": "report"}], "fixes"),
    ([{"step": "read", "library": "bioc-affy", "call": "f", "fixes": {"x": True}, "output": "report"}], "fixes"),
    ([{"step": "read", "library": "bioc-affy", "call": "f", "fixes": {"x": ""}, "output": "report"}], "fixes"),
    ([{"step": "read", "library": "bioc-affy", "call": "f",
       "takes": {"x": "arrays"}, "fixes": {"x": "TRUE"}, "output": "report"}], "both"),
    ([{"step": "read", "library": "bioc-affy", "call": "f", "output": "missing"}], "missing"),
    ([{"step": "read", "library": "bioc-affy", "call": "f", "takes": {"x": "arrays"}}], "report"),
])
def test_wraps_rejects_invalid_wiring(parse, wraps, reason):
    candidate = tool(inputs={"arrays": {"type": "dir"}}, outputs={"report": {"type": "dir"}}, wraps=wraps)
    with pytest.raises(PackError) as error:
        parse(tools={"qc": candidate})
    assert "qc" in str(error.value) and reason in str(error.value)


@pytest.mark.parametrize("effect,reason", [
    ({"kind": "writes", "target": "temp"}, "by"),
    ({"kind": "writes", "target": "temp", "by": "unknown"}, "unknown"),
    ({"kind": "writes", "target": "temp", "by": "arrays"}, "arrays"),
    ({"kind": "writes", "target": "temp", "by": 1}, "by"),
])
def test_wrapped_tool_requires_valid_effect_by(parse, effect, reason):
    candidate = tool(
        inputs={"arrays": {"type": "dir"}},
        outputs={"report": {"type": "dir"}},
        wraps=[{"step": "read", "library": "bioc-affy", "call": "affy::ReadAffy",
                "takes": {"celfile.path": "arrays"}, "output": "report"}],
        effects=[effect],
        repeat="safe",
    )
    with pytest.raises(PackError) as error:
        parse(tools={"qc": candidate})
    assert "qc" in str(error.value) and reason in str(error.value)
