"""Working-pack evidence exercises the declared argv, runtime and output boundary."""
import os
import shutil
import sys
import tomllib

import pytest

from lore.packs._errors import PackError
from lore.packs._pack import load_pack
from lore.packs._reader import working_tree

from .conftest import put


def script(root, path, body):
    target = put(root, path, f"#!{sys.executable}\n" + body)
    target.chmod(0o755)
    return target


def working_pack(tmp_path, body, *, needs="[]", other=""):
    root = tmp_path / "working pack" / "widgets"
    put(root, "PACK.toml", f'''name = "widgets"
description = "Exercise examples"
builds = []
[types.note]
description = "One note"
format = "text"
[types.tree]
description = "Report files"
format = "directory"
[transforms.copy]
description = "Copy a note"
path = "tools/copy"
needs = {needs}
[transforms.copy.inputs.note]
type = "note"
[transforms.copy.inputs.extra]
type = "note"
optional = true
[transforms.copy.params.upper]
type = "boolean"
description = "Use uppercase"
default = true
[transforms.copy.outputs.report]
type = "tree"
{other}
''')
    put(root, "sources.toml", "")
    script(root, "tools/copy", body)
    put(root, "cases/copy/good/inputs/note.txt", "ok\n")
    put(root, "cases/copy/good/expected/report/nested/result", "OK\n")
    return root


HEADER = '''import os, sys
from pathlib import Path
args = dict(zip(sys.argv[1::2], sys.argv[2::2], strict=True))
out = Path(args["--out"])
'''
COPY = HEADER + '''text = Path(args["--note"]).read_text()
(out / "report/nested").mkdir(parents=True)
(out / "report/nested/result").write_text(text.upper() if args["--upper"] == "true" else text)
'''


def run(root, *names, path=os.defpath):
    from lore.packs._exercise import exercise
    pack = load_pack(working_tree(root.parent), root.name)
    return exercise(root, pack, names, {"PATH": path, "SECRET_SENTINEL": "fake"})


def test_success_and_refusal_with_relative_runtime_and_fresh_environments(tmp_path, monkeypatch):
    probe = '''import os, sys
from pathlib import Path
assert os.environ["LC_ALL"] == "C"
assert os.environ["TZ"] == "UTC"
assert "SECRET_SENTINEL" not in os.environ
assert not list(Path.home().iterdir())
Path.home().joinpath("used").touch()
print('runtime "β" 2', file=sys.stderr)
'''
    script(tmp_path, "my bin/probe", probe)
    monkeypatch.chdir(tmp_path)
    isolation = '''import shutil
assert shutil.which('probe') is not None
assert os.environ["LC_ALL"] == "C" and os.environ["TZ"] == "UTC"
assert "SECRET_SENTINEL" not in os.environ
assert not Path("previous").exists() and not (Path.home() / "used").exists()
Path("previous").touch()
(Path.home() / "used").touch()
assert not list(out.iterdir())
assert "--extra" not in args
if args["--upper"] == "bad":
    (out / "partial").touch()
    print("cannot parse upper", file=sys.stderr)
    sys.exit(7)
'''
    root = working_pack(tmp_path, HEADER + isolation + COPY.removeprefix(HEADER), needs='["probe"]')
    put(root, "cases/copy/plain/inputs/note.txt", "small\n")
    put(root, "cases/copy/plain/expected/report/nested/result", "small\n")
    put(root, "cases/copy/plain/params.toml", "upper = false\n")
    put(root, "cases/copy/bad/inputs/note.txt", "ignored")
    put(root, "cases/copy/bad/params.toml", 'upper = "bad"\n')
    put(root, "cases/copy/bad/refuses", "parse upper\n")
    record = tomllib.loads(run(root, path="my bin"))["exercised"]["copy"]
    assert record["runtime"] == ['runtime "β" 2']
    assert len(record["digest"]) == 64
    assert not (root / "previous").exists()


@pytest.mark.parametrize("damage", [
    '(out / "report/nested/result").unlink()',
    '(out / "report/nested/result").write_bytes(b"OK")',
    '(out / "report/nested/extra").touch()',
    '(out / "extra").mkdir()',
    '(out / "report/nested/extra").mkdir()',
    '(out / "report/nested/result").unlink(); (out / "report/nested/result").mkdir()',
    '(out / "report/nested/result").rename(out / "result"); (out / "report/nested/result").symlink_to(out / "result")',
    'print("unexpected output")',
    'sys.exit(3)',
])
def test_incomplete_or_unexpected_output_names_case(tmp_path, damage):
    root = working_pack(tmp_path, COPY + damage + "\n")
    with pytest.raises(PackError, match="copy/good"):
        run(root)


@pytest.mark.parametrize("result", ["sys.exit(0)", 'sys.stderr.write("unrelated"); sys.exit(1)'])
def test_refusal_needs_matching_reason_and_failure(tmp_path, result):
    root = working_pack(tmp_path, HEADER + 'if args["--upper"] == "bad":\n    ' + result + "\n" +
                        COPY.removeprefix(HEADER))
    put(root, "cases/copy/bad/params.toml", 'upper = "bad"\n')
    put(root, "cases/copy/bad/refuses", "bad upper\n")
    with pytest.raises(PackError, match="copy/bad"):
        run(root)


@pytest.mark.parametrize("version_probe", [None, "print('1'); quit(1)", "print('  ')"])
def test_missing_failed_or_empty_version_prevents_evidence(tmp_path, version_probe):
    if version_probe is not None:
        script(tmp_path, "probe", version_probe)
    root = working_pack(tmp_path, COPY, needs='["probe"]')
    with pytest.raises(PackError, match="probe"):
        run(root, path=str(tmp_path))


MORE = '''[transforms.second]
description = "Second transform"
path = "tools/second"
needs = []
[transforms.second.inputs.note]
type = "note"
[transforms.second.outputs.result]
type = "note"
[tools.effect]
description = "Effectful tool"
path = "tools/second"
needs = []
effects = []
reproducible = false
'''


def test_selection_validated_before_any_code_runs(tmp_path):
    marker = tmp_path / "called"
    root = working_pack(tmp_path, f"from pathlib import Path\nPath({str(marker)!r}).touch()\n" + COPY, other=MORE)
    script(root, "tools/second", "")
    with pytest.raises(PackError, match="unknown"):
        run(root, "copy", "unknown")
    assert not marker.exists()


def test_batch_discards_earlier_record_on_later_failure(tmp_path, capsys):
    root = working_pack(tmp_path, COPY, other=MORE)
    script(root, "tools/second", HEADER + '(out / "result.txt").write_text("different")')
    put(root, "cases/second/small/inputs/note.txt", "ok")
    put(root, "cases/second/small/expected/result.txt", "handwritten")
    assert "copy" in tomllib.loads(run(root, "copy"))["exercised"]
    with pytest.raises(PackError, match="second/small"):
        run(root, "copy", "second")
    assert capsys.readouterr().out == ""


def test_refusals_only_and_no_cases_leave_declared_with_reason(tmp_path, capsys):
    root = working_pack(tmp_path, 'import sys\nprint("no inputs", file=sys.stderr)\nsys.exit(1)', other=MORE)
    script(root, "tools/second", "")
    shutil.rmtree(root / "cases/copy")
    put(root, "cases/copy/refusal/refuses", "no inputs")
    assert run(root) == ""
    diagnostic = capsys.readouterr().err
    assert "copy" in diagnostic and "expected" in diagnostic
    assert "second" in diagnostic and "no cases" in diagnostic


def test_script_cannot_change_its_input_and_invalidate_the_fixture(tmp_path):
    root = working_pack(tmp_path, COPY + 'Path(args["--note"]).write_text("changed")\n')
    assert "copy" in tomllib.loads(run(root))["exercised"]
    assert (root / "cases/copy/good/inputs/note.txt").read_text() == "ok\n"


def test_final_recheck_detects_changed_dependency(tmp_path):
    root = working_pack(tmp_path, COPY + 'with Path(__file__).open("a") as target: target.write("# new bytes\\n")\n')
    with pytest.raises(PackError, match="copy.*changed"):
        run(root)


def test_copied_directory_input_supplies_nested_bytes(tmp_path):
    root = working_pack(tmp_path, HEADER + '''
source = Path(args["--note"]) / "sub" / "content"
(out / "report/nested").mkdir(parents=True)
(out / "report/nested/result").write_bytes(source.read_bytes())
source.unlink()
''')
    manifest = root / "PACK.toml"
    manifest.write_text(manifest.read_text().replace('inputs.note]\ntype = "note"', 'inputs.note]\ntype = "tree"'))
    (root / "cases/copy/good/inputs/note.txt").unlink()
    original = put(root, "cases/copy/good/inputs/note/sub/content", "OK\n")
    assert "copy" in tomllib.loads(run(root))["exercised"]
    assert original.read_bytes() == b"OK\n"


def wrapped_tool_pack(tmp_path, *, versions_body, tool_body, check_body):
    root = tmp_path / "pack" / "microarray"
    put(root, "PACK.toml", '''name = "microarray"
description = "QC wrapper example"
builds = ["b1"]
[types.cel-directory]
description = "Directory of CEL files."
format = "directory"
[types.sample-sheet]
description = "Sample sheet CSV."
format = "csv"
schema = "schemas/samples.json"
[types.html-report]
description = "HTML report directory."
format = "directory"
[tools.qc-report]
description = "Render microarray QC report."
path = "tools/qc_report"
needs = ["probe"]
reproducible = false
repeat = "safe"
[tools.qc-report.inputs.arrays]
type = "cel-directory"
[tools.qc-report.inputs.samples]
type = "sample-sheet"
[tools.qc-report.params.group]
type = "string"
description = "Grouping column"
default = "group"
[tools.qc-report.outputs.report]
type = "html-report"
[[tools.qc-report.wraps]]
step = "read"
library = "bioc-affy"
call = "affy::ReadAffy"
takes = { "celfile.path" = "arrays", phenoData = "samples" }
[[tools.qc-report.wraps]]
step = "render"
library = "bioc-aqm"
call = "arrayQualityMetrics::arrayQualityMetrics"
takes = { expressionset = "read", outdir = "report", intgroup = "group" }
fixes = { "do.logtransform" = "TRUE", force = "FALSE" }
[[tools.qc-report.effects]]
kind = "writes"
target = "R temp directory"
by = "render"
''')
    put(root, "sources.toml", '''[bioc-affy]
kind = "software"
title = "affy"
package = "affy"
version = "1.92.0"
document = "affy vignette"
[bioc-aqm]
kind = "software"
title = "arrayQualityMetrics"
package = "arrayQualityMetrics"
version = "3.70.0"
document = "aqm vignette"
[bioc-affyplm]
kind = "software"
title = "affyPLM"
package = "affyPLM"
version = "1.90.0"
document = "affyPLM vignette"
[paper]
kind = "publication"
title = "Paper"
doi = "10.1000/p"
''')
    put(root, "schemas/samples.json", '''{
  "$schema": "https://datapackage.org/profiles/2.0/tableschema.json",
  "fields": [
    {"name": "sample", "type": "string", "constraints": {"required": true, "unique": true}},
    {"name": "group", "type": "string", "constraints": {"required": true}}
  ]
}
''')
    put(root, "builds/b1/BUILD.toml", '''strategy = "quick"
before = "none"
exclusions = []
exclusions_kept = true
gaps = []
read = []
[seed]
prompt = "wrap qc"
sources = ["bioc-affy"]
[[steps]]
what = "build"
session = "s"
model = "m"
start = "2026-12-07T00:00:00Z"
end = "2026-12-07T00:10:00Z"
''')
    script(tmp_path, "bin/probe", 'print("Rscript 4.6.2")\n')
    script(root, "tools/qc_report", f'''import csv, os, sys
from pathlib import Path
if sys.argv[1:] == ["--versions"]:
{versions_body}
    sys.exit(0)
args = dict(zip(sys.argv[1::2], sys.argv[2::2], strict=True))
out = Path(args["--out"])
{tool_body}
''')
    put(root, "cases/qc-report/basic/inputs/arrays/s2.CEL", "cel2")
    put(root, "cases/qc-report/basic/inputs/arrays/s1.CEL", "cel1")
    put(root, "cases/qc-report/basic/inputs/samples.csv", "sample,group\ns1,ctrl\ns2,treat\n")
    script(root, "cases/qc-report/basic/check", check_body)
    put(root, "cases/qc-report/mismatch/inputs/arrays/other.CEL", "cel")
    put(root, "cases/qc-report/mismatch/inputs/samples.csv", "sample,group\ns1,ctrl\n")
    put(root, "cases/qc-report/mismatch/refuses", "missing CEL for s1\n")
    return root


QC_VERSIONS = '''    print("bioc-affy 1.92.0")
    print("bioc-aqm 3.70.0")
    print("bioc-affyplm 1.90.0")
'''

QC_TOOL = '''arrays = {p.stem for p in Path(args["--arrays"]).glob("*.CEL")}
with Path(args["--samples"]).open() as f:
    rows = list(csv.DictReader(f))
for row in rows:
    if row["sample"] not in arrays:
        print(f"missing CEL for {row['sample']}", file=sys.stderr)
        sys.exit(1)
report = out / "report"
report.mkdir()
body = "".join(f"<tr><td>{r['sample']}</td><td>{r[args['--group']]}</td></tr>" for r in rows)
(report / "index.html").write_text(f"<html><body><table>{body}</table><section>RLE NUSE</section></body></html>")
'''

QC_CHECK = '''import os, sys
from pathlib import Path
assert os.environ["LC_ALL"] == "C" and os.environ["TZ"] == "UTC"
assert "SECRET_SENTINEL" not in os.environ
assert len(sys.argv) == 3 and sys.argv[1] == "--out"
html = (Path(sys.argv[2]) / "report/index.html").read_text()
assert "<tr><td>s1</td><td>ctrl</td></tr>" in html
assert "<tr><td>s2</td><td>treat</td></tr>" in html
assert "RLE" in html and "NUSE" in html
'''


def test_wrapped_tool_exercise_with_versions_and_check_case(tmp_path):
    root = wrapped_tool_pack(tmp_path, versions_body=QC_VERSIONS, tool_body=QC_TOOL, check_body=QC_CHECK)
    emitted = run(root, path=str(tmp_path / "bin"))
    record = tomllib.loads(emitted)["exercised"]["qc-report"]
    assert record["runtime"] == ["Rscript 4.6.2"]
    assert record["versions"] == {"bioc-affy": "1.92.0", "bioc-affyplm": "1.90.0", "bioc-aqm": "3.70.0"}
    assert len(record["digest"]) == 64
    with (root / "builds/b1/BUILD.toml").open("a") as out:
        out.write("\n" + emitted)
    pack = load_pack(working_tree(root.parent), root.name)
    assert pack.exercised == {"qc-report"}


@pytest.mark.parametrize("versions_body,reason", [
    ('    sys.exit(2)\n', "--versions"),
    ('    pass\n', "--versions"),
    ('    print("bioc-affy")\n', "--versions"),
    ('    print("bioc-affy 1.92.0")\n', "bioc-aqm"),
    ('    print("bioc-affy 1.91.0")\n    print("bioc-aqm 3.70.0")\n', "1.91.0"),
    ('    print("bioc-affy 1.92.0")\n    print("bioc-aqm 3.70.0")\n    print("bioc-affyplm 1.89.0")\n', "1.89.0"),
    ('    print("bioc-affy 1.92.0")\n    print("bioc-aqm 3.70.0")\n    print("unknown 1.0")\n', "unknown"),
    ('    print("bioc-affy 1.92.0")\n    print("bioc-aqm 3.70.0")\n    print("paper 1.0")\n', "paper"),
    ('    print("bioc-affy 1.92.0")\n    print("bioc-affy 1.92.0")\n    print("bioc-aqm 3.70.0")\n', "bioc-affy"),
])
def test_wrapped_callable_refuses_bad_versions_report(tmp_path, versions_body, reason):
    root = wrapped_tool_pack(tmp_path, versions_body=versions_body, tool_body=QC_TOOL, check_body=QC_CHECK)
    with pytest.raises(PackError, match=reason):
        run(root, "qc-report", path=str(tmp_path / "bin"))


def test_tool_check_failure_reports_case_and_diagnostic(tmp_path):
    bad_check = 'import sys\nprint("missing RLE section", file=sys.stderr)\nsys.exit(1)\n'
    root = wrapped_tool_pack(tmp_path, versions_body=QC_VERSIONS, tool_body=QC_TOOL, check_body=bad_check)
    with pytest.raises(PackError, match="qc-report/basic.*missing RLE section"):
        run(root, "qc-report", path=str(tmp_path / "bin"))


@pytest.mark.parametrize("damage,reason", [
    ('pass', "missing output report"),
    ('(out / "report").write_text("not a dir")', "directory"),
    ('(out / "report").mkdir(); (out / "stray.txt").write_text("x")', "unexpected output stray.txt"),
    ('(out / "report").mkdir(); (out / "report/link").symlink_to(out / "report")', "regular files"),
])
def test_tool_check_validates_declared_outputs_before_running_check(tmp_path, damage, reason):
    marker = tmp_path / "check-ran"
    check = f'from pathlib import Path\nPath({str(marker)!r}).touch()\n'
    root = wrapped_tool_pack(tmp_path, versions_body=QC_VERSIONS, tool_body=damage, check_body=check)
    (root / "cases/qc-report/mismatch/refuses").unlink()
    shutil.rmtree(root / "cases/qc-report/mismatch")
    with pytest.raises(PackError, match=reason):
        run(root, "qc-report", path=str(tmp_path / "bin"))
    assert not marker.exists()


def test_tool_check_validates_typed_csv_output_before_check(tmp_path):
    root = tmp_path / "pack" / "csvtool"
    put(root, "PACK.toml", '''name = "csvtool"
description = "Typed tool output"
builds = []
[types.scores]
description = "Scores"
format = "csv"
schema = "schemas/scores.json"
[tools.score]
description = "Write scores"
path = "tools/score"
needs = []
reproducible = false
effects = []
[tools.score.outputs.scores]
type = "scores"
''')
    put(root, "sources.toml", "")
    put(root, "schemas/scores.json", '''{
  "$schema": "https://datapackage.org/profiles/2.0/tableschema.json",
  "fields": [{"name": "n", "type": "integer", "constraints": {"required": true}}]
}
''')
    script(root, "tools/score", HEADER + '(out / "scores.csv").write_text("n\\nnot-an-int\\n")\n')
    marker = tmp_path / "check-ran"
    script(root, "cases/score/one/check", f'from pathlib import Path\nPath({str(marker)!r}).touch()\n')
    with pytest.raises(PackError, match="integer"):
        run(root, "score")
    assert not marker.exists()


def test_refusal_only_tool_stays_declared_with_reason(tmp_path, capsys):
    root = wrapped_tool_pack(tmp_path, versions_body=QC_VERSIONS, tool_body=QC_TOOL, check_body=QC_CHECK)
    shutil.rmtree(root / "cases/qc-report/basic")
    assert run(root, "qc-report", path=str(tmp_path / "bin")) == ""
    err = capsys.readouterr().err
    assert "qc-report" in err and "check" in err


def test_wrapped_transform_checks_versions_and_emits_them(tmp_path):
    root = tmp_path / "pack" / "wtrans"
    put(root, "PACK.toml", '''name = "wtrans"
description = "Wrapped transform"
builds = []
[types.out]
description = "Out"
format = "text"
[transforms.norm]
description = "Normalize"
path = "tools/norm"
needs = []
[transforms.norm.outputs.val]
type = "out"
[[transforms.norm.wraps]]
step = "calc"
library = "lib-a"
call = "a::calc"
output = "val"
''')
    put(root, "sources.toml", '''[lib-a]
kind = "software"
title = "Lib A"
package = "a"
version = "1.2"
document = "doc"
''')
    script(root, "tools/norm", '''import sys
from pathlib import Path
if sys.argv[1:] == ["--versions"]:
    print("lib-a 1.2")
    sys.exit(0)
args = dict(zip(sys.argv[1::2], sys.argv[2::2], strict=True))
(Path(args["--out"]) / "val.txt").write_text("42\\n")
''')
    put(root, "cases/norm/one/expected/val.txt", "42\n")
    emitted = run(root, "norm")
    assert tomllib.loads(emitted)["exercised"]["norm"]["versions"] == {"lib-a": "1.2"}


def test_launcher_image_and_recipe_evidence(tmp_path, capsys):
    from lore.cli import main

    root = wrapped_tool_pack(tmp_path, versions_body=QC_VERSIONS, tool_body=QC_TOOL, check_body=QC_CHECK)
    manifest = root / "PACK.toml"
    manifest.write_text(manifest.read_text().replace("[tools.qc-report]\n",
                        '[tools.qc-report]\nenvironment_recipe = "env/Dockerfile"\n'))
    recipe = put(root, "env/Dockerfile", "FROM example\n")
    image = "sha256:" + "7" * 64
    argv = ["pack", "exercise", str(root), "qc-report", "--docker-image-id", image]
    assert main(argv, {"PATH": str(tmp_path / "bin")}, tmp_path) == 0
    emitted = capsys.readouterr().out
    assert tomllib.loads(emitted)["exercised"]["qc-report"]["docker_image_id"] == image
    with (root / "builds/b1/BUILD.toml").open("a") as out:
        out.write("\n" + emitted)
    put(root, "README.md", "unrelated")
    assert load_pack(working_tree(root.parent), root.name).exercised == {"qc-report"}
    recipe.write_text("FROM other\n")
    assert not load_pack(working_tree(root.parent), root.name).exercised
    assert main(argv[:-1] + ["latest"], {"PATH": ""}, tmp_path) == 1
    assert "docker_image_id" in capsys.readouterr().err
    build = root / "builds/b1/BUILD.toml"
    build.write_text(build.read_text().replace(image, "latest"))
    with pytest.raises(PackError, match="docker_image_id"):
        load_pack(working_tree(root.parent), root.name)
