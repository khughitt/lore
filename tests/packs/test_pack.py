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



def test_old_tool_has_no_typed_boundary(tmp_path):
    base = write_pack(tmp_path)
    manifest = base / "PACK.toml"
    manifest.write_text(manifest.read_text().split("[tools.count-widgets]")[0] +
                        '[tools.count-widgets]\ndescription="Counts"\npath="tools/count"\n')
    with pytest.raises(PackError, match="needs|effects|reproducible"):
        load_pack(working_tree(tmp_path), "packs/widgets")


def test_empty_callable_index(tmp_path):
    base = write_pack(tmp_path)
    manifest = base / "PACK.toml"
    manifest.write_text(manifest.read_text().split("[tools.count-widgets]")[0])
    pack = load_pack(working_tree(tmp_path), "packs/widgets")
    assert not pack.transforms and not pack.tools and not pack.exercised


def test_only_current_success_case_can_earn_exercised(tmp_path):
    base = write_pack(tmp_path)
    manifest = base / "PACK.toml"
    with manifest.open("a") as out:
        out.write("""
[types.words]
description = "A line of text"
format = "text"
[transforms.echo]
description = "Write a greeting"
path = "tools/count"
needs = []
[transforms.echo.outputs.greeting]
type = "words"
""")
    case = base / "cases/echo/hello"
    case.mkdir(parents=True)
    (case / "refuses").write_text("refused\n")
    build = base / "builds/quick/BUILD.toml"
    original = build.read_text()
    def load():
        return load_pack(working_tree(tmp_path), "packs/widgets")

    def record():
        pack = load()
        build.write_text(original + f'\n[exercised.echo]\ndigest="{pack.digests["echo"]}"\nruntime=[]\n'
                         + f'\n[exercised.count-widgets]\ndigest="{"0" * 64}"\nruntime=[]\n')
    record()
    assert load().exercised == set()
    (case / "refuses").unlink()
    expected = case / "expected/greeting.txt"
    expected.parent.mkdir()
    expected.write_text("hi\n")
    assert load().exercised == set()
    record()
    assert load().exercised == {"echo"}
    expected.write_text("bye\n")
    assert load().exercised == set()


def test_current_receipt_reports_each_declared_runtime(tmp_path):
    base = write_pack(tmp_path)
    manifest = base / "PACK.toml"
    with manifest.open("a") as stream:
        stream.write('\n[transforms.greet]\ndescription="Greet"\npath="tools/count"\nneeds=["python3"]\n')
    reader = working_tree(tmp_path)
    digest = load_pack(reader, "packs/widgets").digests["greet"]
    build = base / "builds/quick/BUILD.toml"
    with build.open("a") as stream:
        stream.write(f'\n[exercised.greet]\ndigest="{digest}"\nruntime=[]\n')
    with pytest.raises(PackError, match="runtime"):
        load_pack(reader, "packs/widgets")


def test_wrapped_tool_exercised_and_extra_version_staleness(tmp_path):
    base = write_pack(tmp_path)
    with (base / "sources.toml").open("a") as out:
        out.write('''
[extra-lib]
kind = "software"
title = "Extra"
package = "extra"
version = "2.0"
document = "Manual"
''')
    with (base / "PACK.toml").open("a") as out:
        out.write('''
[types.report]
description = "HTML report"
format = "directory"
[tools.qc]
description = "QC wrapper"
path = "tools/count"
needs = []
reproducible = false
repeat = "safe"
[tools.qc.outputs.report]
type = "report"
[[tools.qc.wraps]]
step = "render"
library = "manual"
call = "w::render"
takes = { outdir = "report" }
[[tools.qc.effects]]
kind = "writes"
target = "temp dir"
by = "render"
''')
    case = base / "cases/qc/basic"
    case.mkdir(parents=True)
    check = case / "check"
    check.write_text("#!/bin/sh\nexit 0\n")
    check.chmod(0o755)

    def load():
        return load_pack(working_tree(tmp_path), "packs/widgets")

    digest = load().digests["qc"]
    build = base / "builds/quick/BUILD.toml"
    original = build.read_text()

    # Missing versions on a wrapped callable is an error.
    build.write_text(original + f'\n[exercised.qc]\ndigest="{digest}"\nruntime=[]\n')
    with pytest.raises(PackError, match="versions"):
        load()

    # Missing a wrapped library in versions is an error.
    build.write_text(original + f'\n[exercised.qc]\ndigest="{digest}"\nruntime=[]\nversions={{ extra-lib = "2.0" }}\n')
    with pytest.raises(PackError, match="manual"):
        load()

    # Valid wrapped + extra library versions marks the tool exercised.
    build.write_text(original + f'\n[exercised.qc]\ndigest="{digest}"\nruntime=[]\n'
                     'versions={ manual = "1", extra-lib = "2.0" }\n')
    assert load().exercised == {"qc"}

    # Bumping an extra reported library in sources.toml makes the record stale rather than failing.
    sources_path = base / "sources.toml"
    sources_path.write_text(sources_path.read_text().replace('version = "2.0"', 'version = "2.1"'))
    assert load().exercised == set()

    # An unwrapped callable refuses versions in a matching-digest record.
    sources_path.write_text(sources_path.read_text().replace('version = "2.1"', 'version = "2.0"'))
    unwrapped_digest = load().digests["count-widgets"]
    build.write_text(original + f'\n[exercised.count-widgets]\ndigest="{unwrapped_digest}"\nruntime=[]\n'
                     'versions={ manual = "1" }\n')
    with pytest.raises(PackError, match="versions"):
        load()
