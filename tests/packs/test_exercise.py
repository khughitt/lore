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
    for name in ("effect", "unknown"):
        with pytest.raises(PackError, match=name):
            run(root, "copy", name)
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
