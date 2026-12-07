"""Static pack cases and their content-addressed build evidence."""
from dataclasses import replace
import json

import pytest

from lore.packs import _cases
from lore.packs._callables import parse_callables
from lore.packs._errors import PackError
from lore.packs._reader import at_commit, working_tree
from lore.packs._sources import Source
from lore.packs._types import parse_types
from .conftest import commit_all, init, put

BASE = "packs/example"
CASE = "cases/measure/working"
REFUSAL = "cases/measure/invalid"


@pytest.fixture
def sample(tmp_path):
    store = init(tmp_path / "store")
    pack = store / BASE
    put(pack, "tools/measure", "#!/bin/sh\nexit 5\n").chmod(0o755)
    put(pack, CASE + "/inputs/source.json", '{"ok": true}')
    put(pack, CASE + "/expected/result/nested/readout", "8")
    put(pack, REFUSAL + "/inputs/source.json", "[invalid JSON")
    put(pack, REFUSAL + "/params.toml", 'limit = "many"')
    put(pack, REFUSAL + "/refuses", "bad input\n")
    types = {
        "doc": {"description": "Data", "format": "json"},
        "tree": {"description": "Files", "format": "directory"},
    }
    declaration = {
        "path": "tools/measure", "description": "Mésure", "needs": [],
        "inputs": {"source": {"type": "doc"}, "other": {"type": "doc", "optional": True}},
        "outputs": {"result": {"type": "tree"}},
        "params": {"limit": {"type": "integer", "description": "Limit", "default": 5}},
    }
    components, _ = parse_callables(working_tree(store), BASE, {"transforms": {"measure": declaration}}, types, set(), {})
    component = components["measure"]
    return pack, component, types


def load(reader, component, types):
    return _cases.load_cases(reader, BASE, {"measure": component}, parse_types(reader, BASE, types))


def digest(reader, component, types, sources=None):
    return _cases.exercise_digest(reader, BASE, component, parse_types(reader, BASE, types), types, sources or {})


def test_static_cases_and_digest_match_at_pin_despite_working_edits(sample):
    pack, component, types = sample
    store = pack.parents[1]
    commit = commit_all(store, "cases")
    disk = working_tree(store)
    cases = load(disk, component, types)["measure"]
    refusal, success = cases
    assert (refusal.name, refusal.params, refusal.refuses, refusal.expected) == (
        "invalid", {"limit": "many"}, "bad input", None)
    assert (success.name, success.params, success.refuses) == ("working", {}, None)
    assert success.inputs == {"source": BASE + "/" + CASE + "/inputs/source.json"}
    assert success.expected == {"result": BASE + "/" + CASE + "/expected/result"}
    original = digest(disk, component, types)
    put(pack, CASE + "/inputs/source.json", "malformed")
    pin = at_commit(store, commit)
    assert load(pin, component, types)["measure"] == cases
    assert digest(pin, component, types) == original
    with pytest.raises(PackError, match="source.json"):
        load(disk, component, types)


@pytest.mark.parametrize(("path", "contents", "reason"), [
    ("cases/stray/working/refuses", "oops", "stray"),
    (CASE + "/annotation", "extra", "annotation"),
    (CASE + "/inputs/unknown.json", "{}", "unknown"),
    (CASE + "/expected/extra", "x", "extra"),
    (CASE + "/refuses", "both", "expected"),
    (CASE + "/params.toml", 'limit = "many"', "limit"),
    (CASE + "/params.toml", "other = 42", "other"),
    (REFUSAL + "/params.toml", "limit = [1]", "limit"),
    (REFUSAL + "/params.toml", "limit = 2000-04-07", "limit"),
    (REFUSAL + "/params.toml", "limit = {a=1}", "limit"),
    (REFUSAL + "/refuses", "two\nlines", "refuses"),
    (REFUSAL + "/refuses", " \t\n", "refuses"),
])
def test_case_errors_name_the_offending_entry(sample, path, contents, reason):
    pack, component, types = sample
    put(pack, path, contents)
    component = replace(component, kind="tool")
    with pytest.raises(PackError, match=reason):
        load(working_tree(pack.parents[1]), component, types)


def test_refusal_may_omit_required_args_success_must_supply_them(sample):
    pack, component, types = sample
    (pack / REFUSAL / "inputs/source.json").unlink()
    (pack / REFUSAL / "params.toml").unlink()
    component.params["limit"].pop("default")
    reader = working_tree(pack.parents[1])
    with pytest.raises(PackError, match="limit"):
        load(reader, component, types)
    put(pack, CASE + "/params.toml", "limit = 0")
    assert load(reader, component, types)["measure"][1].params == {"limit": 0}
    (pack / CASE / "inputs/source.json").unlink()
    with pytest.raises(PackError, match="source"):
        load(reader, component, types)


def test_case_needs_complete_outcome(sample):
    pack, component, types = sample
    (pack / REFUSAL / "refuses").unlink()
    with pytest.raises(PackError, match="expected"):
        load(working_tree(pack.parents[1]), component, types)


def test_expected_must_supply_every_output_and_fit_type(sample):
    pack, component, types = sample
    component.outputs["report"] = {"type": "doc"}
    reader = working_tree(pack.parents[1])
    with pytest.raises(PackError, match="report"):
        load(reader, component, types)
    put(pack, CASE + "/expected/report.json", "not JSON")
    with pytest.raises(PackError, match="report.json"):
        load(reader, component, types)


def test_empty_descendant_is_unrepresentable_as_directory_case_data(sample):
    pack, component, types = sample
    (pack / CASE / "expected/result/empty").mkdir()
    with pytest.raises(PackError, match="empty"):
        load(working_tree(pack.parents[1]), component, types)


def test_digest_covers_only_the_declared_dependencies(sample):
    pack, component, types = sample
    reader = working_tree(pack.parents[1])
    before = digest(reader, component, types)
    put(pack, "builds/ran/BUILD.toml", f'[exercised.measure]\ndigest="{before}"\nruntime=[]')
    put(pack, "cases/another/test/refuses", "another case")
    types["unused"] = {"format": "text", "description": "Unrelated"}
    assert digest(reader, component, types) == before
    for path in ("tools/measure", CASE + "/inputs/source.json", CASE + "/expected/result/nested/readout",
                 REFUSAL + "/refuses", REFUSAL + "/params.toml"):
        entry = pack / path
        raw = entry.read_bytes()
        entry.write_bytes(raw + b" ")
        assert digest(reader, component, types) != before, path
        entry.write_bytes(raw)
    for original in (component.declaration, types["tree"]):
        description = original["description"]
        original["description"] = "Changed"
        assert digest(reader, component, types) != before
        original["description"] = description
    path = pack / REFUSAL
    path.rename(path.with_name("renamed"))
    assert digest(reader, component, types) != before


@pytest.mark.parametrize("entry", [
    None, {"digest": "A"*64, "runtime": []}, {"digest": "f"*64},
    {"digest": "f"*64, "runtime": "python"}, {"digest": "f"*64, "runtime": [" "]},
    {"digest": "f"*64, "runtime": [], "other": True},
    {"digest": "f"*64, "runtime": [], "versions": {}},
    {"digest": "f"*64, "runtime": [], "versions": ["a 1"]},
    {"digest": "f"*64, "runtime": [], "versions": {"Bad": "1"}},
    {"digest": "f"*64, "runtime": [], "versions": {"lib": ""}},
    {"digest": "f"*64, "runtime": [], "versions": {"lib": 1}},
])
def test_exercised_record_is_closed(entry):
    with pytest.raises(PackError, match="BUILD.toml.*exercised"):
        _cases.build_records({"exercised": {"measure": entry}}, "BUILD.toml")


def test_absent_record_and_runtime_evidence_order():
    assert _cases.build_records({}, "BUILD.toml") == {}
    rows = {
        "no-needs": {"digest": "d"*64, "runtime": []},
        "two-needs": {"digest": "e"*64, "runtime": ["Z 2", "A 1"]},
        "wrapped": {"digest": "c"*64, "runtime": ["R 4.6"], "versions": {"bioc-affy": "1.92.0"}},
    }
    assert _cases.build_records({"exercised": rows}, "BUILD.toml") == {
        "no-needs": _cases.ExercisedRecord("d"*64, (), None),
        "two-needs": _cases.ExercisedRecord("e"*64, ("Z 2", "A 1"), None),
        "wrapped": _cases.ExercisedRecord("c"*64, ("R 4.6",), {"bioc-affy": "1.92.0"}),
    }


def test_digest_fixed_vector(tmp_path):
    put(tmp_path / BASE, "tools/p", "").chmod(0o755)
    reader = working_tree(tmp_path)
    row = {"transforms": {"plain": {"path": "tools/p", "description": "π", "needs": []}}}
    components, _ = parse_callables(reader, BASE, row, {}, set(), {})
    assert digest(reader, components["plain"], {}) == (
        "7c9f85a26a45f616f64073308daeb1e184514e9d9e9b6d5955b14ebd13c0ec7a")


def test_nonfinite_number_defaults_have_distinct_digests(sample):
    pack, component, types = sample
    reader = working_tree(pack.parents[1])
    component.params["limit"]["type"] = "number"
    digests = set()
    for value in (float("inf"), float("-inf"), float("nan"), 0.0):
        component.params["limit"]["default"] = value
        digests.add(digest(reader, component, types))
    assert len(digests) == 4


def test_schema_bytes_and_case_membership_affect_digest(sample):
    pack, component, types = sample
    types["doc"] = {"description": "Data", "format": "csv", "schema": "schemas/data.json"}
    schema = {"$schema": "https://datapackage.org/profiles/2.0/tableschema.json",
              "fields": [{"name": "v", "type": "string"}]}
    descriptor = put(pack, "schemas/data.json", json.dumps(schema))
    reader = working_tree(pack.parents[1])
    original = digest(reader, component, types)
    descriptor.write_text(json.dumps(schema, indent=4))
    assert digest(reader, component, types) != original
    descriptor.write_text(json.dumps(schema))
    extra = put(pack, "cases/measure/another/refuses", "refused")
    assert digest(reader, component, types) != original
    extra.unlink()
    assert digest(reader, component, types) == original


def test_digest_refuses_a_non_utf8_dependency_path(sample):
    pack, component, types = sample
    put(pack, CASE + "/expected/result/" + b"\xff".decode("utf-8", "surrogateescape"), "file")
    with pytest.raises(PackError, match="UTF-8"):
        digest(working_tree(pack.parents[1]), component, types)


def test_tool_check_case_validation_pin_and_digest(sample):
    pack, component, types = sample
    store = pack.parents[1]
    tool_component = replace(component, kind="tool")
    check_case = "cases/measure/asserted"
    put(pack, check_case + "/inputs/source.json", '{"ok": true}')
    check_script = put(pack, check_case + "/check", "#!/bin/sh\nexit 0\n")
    check_script.chmod(0o755)
    commit = commit_all(store, "tool check case")
    disk = working_tree(store)

    # Transforms refuse check cases.
    with pytest.raises(PackError, match="expected"):
        load(disk, component, types)

    loaded = {c.name: c for c in load(disk, tool_component, types)["measure"]}
    assert loaded["asserted"].check == BASE + "/" + check_case + "/check"
    assert loaded["asserted"].expected is None and loaded["asserted"].refuses is None

    before = digest(disk, tool_component, types)
    check_script.write_text("#!/bin/sh\n# edited\nexit 0\n")
    assert digest(disk, tool_component, types) != before

    # Mode loss fails on disk but pin still loads.
    check_script.chmod(0o644)
    assert "asserted" in {c.name for c in load(at_commit(store, commit), tool_component, types)["measure"]}
    with pytest.raises(PackError, match="executable"):
        load(disk, tool_component, types)

    # Check case validates required inputs and cannot coexist with expected or refuses.
    check_script.chmod(0o755)
    put(pack, check_case + "/refuses", "conflict\n")
    with pytest.raises(PackError, match="expected"):
        load(disk, tool_component, types)
    (pack / check_case / "refuses").unlink()
    put(pack, check_case + "/inputs/source.json", "not json")
    with pytest.raises(PackError, match="source.json"):
        load(disk, tool_component, types)


def test_wrapped_callable_digest_covers_wrapped_library_sources(tmp_path):
    store = init(tmp_path / "store")
    pack = store / BASE
    put(pack, "tools/run", "#!/bin/sh\nexit 0\n").chmod(0o755)
    types = {"out": {"description": "Output", "format": "text"}}
    sources = {
        "lib-a": Source("lib-a", "software", "Lib A", {"package": "a", "version": "1.0", "document": "doc"}),
        "lib-other": Source("lib-other", "software", "Other", {"package": "o", "version": "2.0", "document": "doc"}),
    }
    row = {"tools": {"wrap": {
        "description": "Wrapped", "path": "tools/run", "needs": [],
        "reproducible": False, "effects": [],
        "outputs": {"result": {"type": "out"}},
        "wraps": [{"step": "run", "library": "lib-a", "call": "a::f", "output": "result"}],
    }}}
    reader = working_tree(store)
    _, tools = parse_callables(reader, BASE, row, types, set(), sources)
    before = digest(reader, tools["wrap"], types, sources)
    # Changing an unrelated source does not change the digest.
    changed_other = {**sources, "lib-other": Source("lib-other", "software", "Other",
                                                    {"package": "o", "version": "9.0", "document": "doc"})}
    assert digest(reader, tools["wrap"], types, changed_other) == before
    # Changing the wrapped library's version invalidates the digest.
    changed_lib = {**sources, "lib-a": Source("lib-a", "software", "Lib A",
                                              {"package": "a", "version": "1.1", "document": "doc"})}
    assert digest(reader, tools["wrap"], types, changed_lib) != before
