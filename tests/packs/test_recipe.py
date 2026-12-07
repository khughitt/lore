import hashlib

import pytest

from lore.packs._errors import PackError
from lore.packs._recipe import Include, resolve_local, resolve_shared
from .conftest import LOCAL_RECIPE, commit_all, git, make_store, make_project, put, write_pack


def test_composition_and_local_file(tmp_path):
    store = make_store(tmp_path / "store")
    commit = git(store, "rev-parse", "HEAD")
    project = make_project(tmp_path / "gadget", LOCAL_RECIPE.format(rev=commit), {"docs/widget-notes.md": "Local."})
    r = resolve_local(project, "widget-analyst", store)
    assert r.role == "Local gadget role." and r.includes == (Include("widgets", commit),)
    assert [(p.name, p.commit) for p in r.packs] == [("widgets", commit)]
    assert r.local[0].sha256 == hashlib.sha256(b"Local.").hexdigest()
    put(project, "docs/widget-notes.md", "Updated.")
    assert resolve_local(project, "widget-analyst", store).id == r.id


BASE = 'name="combo"\ndescription="Combo"\nrole="Top."\n'
PACK = '[[packs]]\nname="widgets"\n'
INCLUDE = '[[include]]\nspecialist="widgets"\n'


def test_same_tree_deduplicated_and_different_refused(tmp_path):
    store = make_store(tmp_path / "store")
    old = git(store, "rev-parse", "HEAD")
    put(store, "specialists/combo.toml", BASE + PACK + PACK + f'rev="{old}"\n')
    commit_all(store, "same pack")
    first = resolve_shared(store, "combo", "HEAD")
    assert len(first.packs) == 1
    put(store, "packs/widgets/other", "changed")
    new = commit_all(store, "new pack")
    with pytest.raises(PackError) as caught:
        resolve_shared(store, "combo", "HEAD")
    assert old in str(caught.value) and new in str(caught.value)


@pytest.mark.parametrize("rev", ["HEAD", "main", "abc1234", None, "f"*40])
def test_invalid_local_pin(tmp_path, rev):
    store = make_store(tmp_path / "store")
    pin = f'rev="{rev}"\n' if rev else ""
    project = make_project(tmp_path / "gadget", BASE + PACK + pin)
    with pytest.raises(PackError) as caught:
        resolve_local(project, "combo", store)
    assert "combo.toml" in str(caught.value)
    if rev == "f"*40:
        assert rev in str(caught.value) and str(store) in str(caught.value)


@pytest.mark.parametrize("path", ["../outside", "/outside", "outside-link"])
def test_layer_stays_in_project(tmp_path, path):
    store = make_store(tmp_path / "store")
    outside = put(tmp_path, "outside", "private")
    project = make_project(tmp_path / "gadget", LOCAL_RECIPE.format(rev=git(store, "rev-parse", "HEAD")).replace("docs/widget-notes.md", path))
    (project / "outside-link").symlink_to(outside)
    with pytest.raises(PackError, match=path):
        resolve_local(project, "widget-analyst", store)


def test_nested_inheritance(tmp_path):
    store = make_store(tmp_path / "store")
    put(store, "specialists/combo.toml", BASE + INCLUDE)
    first = commit_all(store, "nested")
    put(store, "specialists/top.toml", BASE.replace("combo", "top") + INCLUDE.replace("widgets", "combo") + f'rev="{first}"')
    put(store, "packs/widgets/new", "later")
    head = commit_all(store, "top")
    result = resolve_shared(store, "top", head)
    assert result.packs[0].commit == first
    assert result.includes == (Include("combo", first), Include("widgets", first))


@pytest.mark.parametrize("body,error", [
    ('local=[]\n' + PACK, "local"), ("", "packs"), (INCLUDE.replace("widgets", "combo"), "combo.*combo"),
])
def test_invalid_shared_recipe(tmp_path, body, error):
    store = make_store(tmp_path / "store")
    put(store, "specialists/combo.toml", BASE + body)
    commit_all(store, "bad")
    with pytest.raises(PackError, match=error):
        resolve_shared(store, "combo", "HEAD")


def test_colliding_names_and_invalid_pack(tmp_path):
    store = make_store(tmp_path / "store")
    other = write_pack(store, "gadgets")
    put(store, "specialists/combo.toml", BASE + PACK + PACK.replace("widgets", "gadgets"))
    commit_all(store, "collision")
    with pytest.raises(PackError, match="widget-qa"):
        resolve_shared(store, "combo", "HEAD")
    (other / "sources.toml").unlink()
    head = commit_all(store, "incomplete")
    with pytest.raises(PackError, match=head):
        resolve_shared(store, "combo", head)



def test_tool_and_transform_share_provider_namespace(tmp_path):
    store = make_store(tmp_path / "store")
    other = write_pack(store, "gadgets")
    manifest = other / "PACK.toml"
    manifest.write_text(manifest.read_text().split("[skills.widget-qa]")[0] +
                        '[transforms.count-widgets]\ndescription="Count"\npath="tools/count"\nneeds=[]\n')
    (other / "skills/widget-qa/SKILL.md").unlink()
    put(store, "specialists/combo.toml", BASE + PACK + PACK.replace("widgets", "gadgets"))
    commit_all(store, "two providers")
    with pytest.raises(PackError, match="count-widgets supplied by both"):
        resolve_shared(store, "combo", "HEAD")
