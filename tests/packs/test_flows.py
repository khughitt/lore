"""Exercise pack flow freshness, build receipts and pinned delivery."""
import hashlib
import json
from pathlib import Path
import shlex
import shutil

import pytest

from .conftest import commit_all, git, lore, make_store, put, write_pack


FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/packs/inspect"


def append(path, text):
    with path.open("a") as stream:
        stream.write(text)


def add_flow(store, pack):
    flow = pack / "flows/inspect"
    shutil.copytree(FIXTURE, flow)
    append(pack / "PACK.toml", '\n[flows.inspect]\ndescription="Inspect a batch"\n')
    git(store, "add", "--", str(flow))
    tree = git(store, "rev-parse", git(store, "write-tree") + ":" + flow.relative_to(store).as_posix())
    append(pack / "builds/quick/BUILD.toml", f'\n[flow_checks.inspect]\npassed_tree="{tree}"\n')
    return flow


@pytest.fixture
def pack(tmp_path):
    store = make_store(tmp_path / "store")
    pack = store / "packs/widgets"
    add_flow(store, pack)
    return pack


def test_fresh_flow(pack):
    result = lore(pack, "pack", "check", ".")
    assert result.returncode == 0, result.stderr
    assert result.stdout == b"flow inspect: fresh\ntool count-widgets: declared\n"


@pytest.mark.parametrize("change,reason", [
    ("fragment", "inputs"), ("body", "body"), ("moved stamp", "stamp"),
    ("name mismatch", "flow.json"), ("invalid json", "flow.json"),
    ("missing skill", "SKILL.md"), ("missing directory", "missing flow directory"),
    ("undeclared", "undeclared flow"), ("empty undeclared", "undeclared flow"),
    ("skill collision", "also declared as a skill"),
    ("stale receipt", "no passing"), ("missing receipt", "no passing"),
    ("bad receipt", "passed_tree"), ("mode", "no passing"),
])
def test_refuses_flow_with_named_cause(pack, change, reason):
    flow = pack / "flows/inspect"
    skill = flow / "SKILL.md"
    record = pack / "builds/quick/BUILD.toml"
    if change == "fragment":
        append(flow / "flow.md", "Edited.\n")
    elif change == "body":
        append(skill, "Edited.\n")
    elif change == "moved stamp":
        lines = skill.read_bytes().splitlines(keepends=True)
        lines.insert(6, lines.pop(4))
        skill.write_bytes(b"".join(lines))
    elif change == "name mismatch":
        manifest = json.loads((flow / "flow.json").read_text())
        manifest["flow"] = "another"
        put(flow, "flow.json", json.dumps(manifest))
    elif change == "invalid json":
        put(flow, "flow.json", "[")
    elif change == "missing skill":
        skill.unlink()
    elif change == "missing directory":
        shutil.rmtree(flow)
    elif change == "undeclared":
        put(pack, "flows/stray/flow.md", "text")
    elif change == "empty undeclared":
        (pack / "flows/stray").mkdir()
    elif change == "skill collision":
        append(pack / "PACK.toml", '\n[skills.inspect]\ndescription="Same name"\n')
        put(pack, "skills/inspect/SKILL.md", "old")
    elif change == "mode":
        (flow / "flow.md").chmod(0o755)
    elif change == "missing receipt":
        record.write_text(record.read_text().split("[flow_checks.inspect]")[0])
    else:
        value = "0" * 40 if change == "stale receipt" else "bad"
        record.write_text(record.read_text().split("passed_tree=")[0] + f'passed_tree="{value}"\n')
    result = lore(pack, "pack", "check", ".")
    assert result.returncode == 1 and reason.encode() in result.stderr, result.stderr


def test_pull_uses_pinned_render_and_fragments(pack):
    store = pack.parents[1]
    commit_all(store, "include flow")
    (pack / "flows/inspect/nodes/measure.md").unlink()
    load = lore(store, "specialist", "load", "widgets", "--at", "HEAD", "--store", store)
    assert load.returncode == 0, load.stderr
    assert "flows:\n- inspect: Inspect a batch" in load.stdout.decode()
    command = next(line for line in load.stdout.decode().splitlines() if "--flow widgets/inspect" in line)
    show = lore(store, *shlex.split(command)[1:])
    assert show.returncode == 0, show.stderr
    assert show.stdout.startswith((FIXTURE / "SKILL.md").read_bytes())
    fragment = next(line for line in show.stdout.decode().splitlines() if line.endswith("/nodes/measure.md"))
    assert Path(fragment).read_bytes() == (FIXTURE / "nodes/measure.md").read_bytes()


def test_cross_pack_flow_name_refused(pack):
    store = pack.parents[1]
    other = write_pack(store, "second")
    manifest = other / "PACK.toml"
    manifest.write_text(manifest.read_text().replace("widget-qa", "other-qa").replace("count-widgets", "other-count"))
    (other / "skills/widget-qa").rename(other / "skills/other-qa")
    add_flow(store, other)
    append(store / "specialists/widgets.toml", '[[packs]]\nname="second"\n')
    commit_all(store, "duplicate flow")
    result = lore(store, "specialist", "load", "widgets", "--at", "HEAD", "--store", store)
    assert result.returncode == 1 and b"flow inspect supplied by both" in result.stderr, result.stderr


def restamp(store, pack, flow):
    """Refresh the render stamp's inputs hash and the build's passed tree after editing fragments."""
    skill = flow / "SKILL.md"
    inputs = hashlib.sha256()
    for path in sorted(p for p in flow.rglob("*") if p.is_file()):
        relative = path.relative_to(flow).as_posix()
        if relative == "SKILL.md" or relative.startswith("steps/"):
            continue
        inputs.update(f"{relative}\t{hashlib.sha256(path.read_bytes()).hexdigest()}\n".encode())
    text = skill.read_text()
    old = text.split("inputs sha256:")[1][:64]
    skill.write_text(text.replace(old, inputs.hexdigest()))
    git(store, "add", "--", str(flow))
    tree = git(store, "rev-parse", git(store, "write-tree") + ":" + flow.relative_to(store).as_posix())
    record = pack / "builds/quick/BUILD.toml"
    record.write_text(record.read_text().split("passed_tree=")[0] + f'passed_tree="{tree}"\n')


def test_evidence_citations_resolve_against_statements(pack):
    store = pack.parents[1]
    flow = pack / "flows/inspect"
    append(flow / "flow.md", "Evidence is a list of statement IDs, such as `not-cited`.\n")
    append(flow / "nodes/measure.md",
           "Use `de-model` here. Evidence: `wid-meas-001`, `wid-meas-404`.\n"
           "Evidence: `wid-meas-002`.\n")
    put(flow, "steps/one.md", "Evidence: `wid-step-404`.\n")
    restamp(store, pack, flow)
    result = lore(pack, "pack", "check", ".")
    assert result.returncode == 1, result.stderr
    errors = result.stderr.decode().splitlines()
    assert errors == ["lore pack: widgets/flows/inspect/nodes/measure.md:2: unknown statement wid-meas-404"]
    commit_all(store, "dangling citation")
    load = lore(store, "specialist", "load", "widgets", "--at", "HEAD", "--store", store)
    assert load.returncode == 1
    assert b"flows/inspect/nodes/measure.md:2: unknown statement wid-meas-404" in load.stderr, load.stderr


def test_resolved_evidence_citations_pass(pack):
    flow = pack / "flows/inspect"
    append(flow / "nodes/measure.md", "Evidence: `wid-meas-001`, `wid-meas-002`.\n")
    restamp(pack.parents[1], pack, flow)
    result = lore(pack, "pack", "check", ".")
    assert result.returncode == 0, result.stderr


def test_non_utf8_fragment_is_refused(pack):
    flow = pack / "flows/inspect"
    (flow / "nodes/raw.md").write_bytes(b"Evidence: `wid-meas-001`.\xff\n")
    restamp(pack.parents[1], pack, flow)
    result = lore(pack, "pack", "check", ".")
    assert result.returncode == 1
    assert b"widgets/flows/inspect/nodes/raw.md: 'utf-8' codec can't decode" in result.stderr, result.stderr
