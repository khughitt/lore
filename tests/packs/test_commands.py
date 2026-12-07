from .conftest import lore, write_pack


def test_pack_cli(tmp_path):
    base = write_pack(tmp_path)
    check = lore(tmp_path, "pack", "check", base)
    assert (check.returncode, check.stdout, check.stderr) == (0, b"tool count-widgets: declared\n", b"")
    digest = lore(tmp_path, "pack", "digest", base, "wid-meas-002")
    assert digest.returncode == 0 and digest.stdout.strip() in (base / "knowledge/measuring.md").read_bytes()
    (base / "tools/count").unlink()
    (base / "sources.toml").unlink()
    check = lore(tmp_path, "pack", "check", base)
    assert check.returncode == 1 and len(check.stderr.splitlines()) >= 2
    assert all(line.startswith(b"lore pack: ") for line in check.stderr.splitlines())


import hashlib
from pathlib import Path
import shlex
import subprocess
import pytest

from .conftest import GIT_ENV, LOCAL_RECIPE, commit_all, git, make_store, make_project, put


def resolution_of(done):
    assert done.returncode == 0, done.stderr
    return done.stdout.decode().splitlines()[1].split()[1]


def test_load_from_second_project(tmp_path):
    store = make_store(tmp_path / "store")
    head = git(store, "rev-parse", "HEAD")
    tree = git(store, "rev-parse", f"{head}:packs/widgets")
    project = make_project(tmp_path / "gadget", LOCAL_RECIPE.format(rev=head), {"docs/widget-notes.md": "Local note.\n"})
    sub = project / "docs"
    def load():
        return lore(sub, "specialist", "load", "widget-analyst", "--store", store)
    first = load()
    rid = resolution_of(first)
    header = first.stdout.decode()
    assert header.startswith("specialist: widget-analyst (local)\nresolution: ")
    assert f"pack: widgets commit {head} tree {tree}" in header
    assert "local: docs/widget-notes.md sha256 " + hashlib.sha256(b"Local note.\n").hexdigest() in header
    assert f"includes: widgets at {head}" in header
    assert "Local gadget role." in header and "Shared widget role." not in header and "Local note." in header
    put(project, "docs/widget-notes.md", "Updated")
    assert resolution_of(load()) == rid and load().stdout != first.stdout
    put(store, "later", "later")
    after = commit_all(store, "advance")
    put(project, "specialists/widget-analyst.toml", LOCAL_RECIPE.format(rev=after))
    stale = lore(project, "specialist", "show", "widget-analyst", "--store", store, "--resolution", rid, "--topic", "widgets/measuring")
    assert stale.returncode == 1 and b"run load again" in stale.stderr


def test_head_dirty_then_moves_and_printed_command_still_works(tmp_path):
    store = make_store(tmp_path / "a store")
    head = git(store, "rev-parse", "HEAD")
    topic = store / "packs/widgets/knowledge/measuring.md"
    topic.write_text(topic.read_text().replace("flange", "UNCOMMITTED"))
    done = lore(tmp_path, "specialist", "load", "widgets", "--at", "HEAD", "--store", store)
    rid = resolution_of(done)
    assert done.stdout.decode().startswith(f"specialist: widgets (shared at {head})")
    line = next(s for s in done.stdout.decode().splitlines() if "--topic" in s)
    cmd = shlex.split(line)
    assert head in cmd and rid in cmd and str(store) in cmd
    commit_all(store, "new topic")
    stale = lore(tmp_path, "specialist", "show", "widgets", "--at", "HEAD", "--store", store, "--resolution", rid, "--topic", "widgets/measuring")
    assert stale.returncode == 1 and b"run load again" in stale.stderr
    show = lore(tmp_path, *cmd[1:])
    assert show.returncode == 0 and b"at the flange" in show.stdout and b"UNCOMMITTED" not in show.stdout


def test_missing_local_and_resolution(tmp_path):
    store = make_store(tmp_path / "store")
    missing = lore(store, "specialist", "load", "absent", "--store", store)
    assert missing.returncode == 1 and b"pass --at" in missing.stderr
    missing = lore(store, "specialist", "show", "widgets", "--store", store, "--at", "HEAD", "--tool", "widgets/count")
    assert missing.returncode == 2 and b"--resolution" in missing.stderr


@pytest.mark.parametrize("kind,exists", [("topic","measuring"), ("skill","widget-qa"), ("tool","count-widgets")])
def test_unknown_item(tmp_path, kind, exists):
    store = make_store(tmp_path / "store")
    rid = resolution_of(lore(store, "specialist", "load", "widgets", "--at", "HEAD", "--store", store))
    show = lore(store, "specialist", "show", "widgets", "--at", "HEAD", "--store", store, "--resolution", rid, "--" + kind, "widgets/unknown")
    assert show.returncode == 1 and exists.encode() in show.stderr


def test_export_repairs_edits_partial_content_and_modes(tmp_path):
    store = make_store(tmp_path / "store")
    args = ["widgets", "--store", store, "--at", "HEAD"]
    rid = resolution_of(lore(store, "specialist", "load", *args))
    cache = Path(GIT_ENV["HOME"]) / ".cache/lore/packs"
    target = cache / git(store, "rev-parse", "HEAD:packs/widgets")
    put(target, "PACK.toml", "partial")
    put(cache / "abandoned.tmp", "unused", "scratch")
    put(store, "packs/widgets/tools/count", "#!/bin/sh\necho edited\n")
    def show(*option):
        result = lore(store, "specialist", "show", *args, "--resolution", rid, *option)
        assert result.returncode == 0, result.stderr
        return result
    for damage in ("content", "mode", "extra", "none"):
        result = show("--tool", "widgets/count-widgets")
        assert b"replac" in result.stderr
        usage = next(line for line in result.stdout.decode().splitlines() if line.startswith("usage: "))
        tool = Path(shlex.split(usage.removeprefix("usage: "))[0])
        assert subprocess.check_output([tool], env=GIT_ENV) == b"counted\n"
        if damage == "content":
            tool.write_text("edited")
        elif damage == "mode":
            tool.chmod(0o644)
        elif damage == "extra":
            put(target, "unexpected/file", "extra")
    skill = show("--skill", "widgets/widget-qa")
    assert skill.stderr == b"" and skill.stdout.startswith(b"Read checklist.md")
    folder = Path(next(s.split(": ",1)[1] for s in skill.stdout.decode().splitlines() if s.startswith("skill files (pinned): ")))
    assert (folder / "checklist.md").read_text() == "Check widths.\n"


@pytest.mark.parametrize("linked", [False, True])
def test_shared_recipe_requires_at_inside_its_store(tmp_path, linked):
    store = make_store(tmp_path / "store")
    commit = git(store, "rev-parse", "HEAD")
    checkout = store
    if linked:
        checkout = tmp_path / "linked"
        git(store, "worktree", "add", "--detach", str(checkout), commit)
    path = checkout / "specialists/widgets.toml"
    path.write_text(path.read_text().replace("Shared widget role.", "Dirty role.") + f'rev="{commit}"\n')
    result = lore(checkout, "specialist", "load", "widgets", "--store", store)
    assert result.returncode == 1 and b"pass --at" in result.stderr and b"Dirty role." not in result.stdout


def test_unreadable_export_is_repaired(tmp_path):
    store = make_store(tmp_path / "store")
    args = ["widgets", "--store", store, "--at", "HEAD"]
    rid = resolution_of(lore(store, "specialist", "load", *args))
    def pull():
        return lore(store, "specialist", "show", *args, "--resolution", rid, "--skill", "widgets/widget-qa")
    assert pull().returncode == 0
    cache = Path(GIT_ENV["HOME"]) / ".cache/lore/packs"
    support = next(cache.glob("*/skills/widget-qa/checklist.md"))
    support.chmod(0)
    # Root can still read a mode-000 file.
    if support.stat().st_uid == 0:
        pytest.skip("requires an unprivileged user")
    result = pull()
    assert result.returncode == 0 and b"replac" in result.stderr and support.read_text() == "Check widths.\n"


def test_historical_pins_check_tool_contract_at_the_selected_revision(tmp_path):
    store = make_store(tmp_path / "store")
    path = store / "packs/widgets/PACK.toml"
    without_tools = path.read_text().split("[tools.count-widgets]")[0]
    path.write_text(without_tools + '[tools.count-widgets]\ndescription="Count"\npath="tools/count"\n')
    untyped = commit_all(store, "untyped declaration")
    path.write_text(without_tools)
    no_tools = commit_all(store, "no callable")
    old = lore(store, "specialist", "load", "widgets", "--at", untyped, "--store", store)
    assert old.returncode == 1 and b"count-widgets" in old.stderr
    earlier = lore(store, "specialist", "load", "widgets", "--at", no_tools, "--store", store)
    assert earlier.returncode == 0, earlier.stderr
    assert b"--topic widgets/measuring" in earlier.stdout
    assert b"--tool" not in earlier.stdout
