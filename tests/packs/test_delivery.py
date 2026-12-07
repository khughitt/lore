import json
from pathlib import Path
import shlex
import subprocess
import sys

from lore.packs._delivery import load_text, topic_text
from lore.packs._recipe import resolve_shared
from .conftest import GIT_ENV, commit_all, lore, make_store, put


def test_index_and_topic(tmp_path):
    store = make_store(tmp_path / "store")
    r = resolve_shared(store, "widgets", "HEAD")
    index = load_text(r)
    assert ("- measuring: Measuring widgets (2 statements: 1 sourced, 1 reviewed, 1 exercised; "
            "by source kind: analysis 1, publication 1, software 1; 1 open questions)") in index
    assert "## Local layer" not in index and "\nlocal:" not in index
    text = topic_text(r, "widgets", "measuring")
    assert text.index("## Measurements") < text.index("wid-meas-001") < text.index("wid-meas-002") < text.index("- ?")
    assert "digest:" not in text and "by:" not in text



def test_pinned_callable_index_and_pulls(tmp_path, monkeypatch):
    store = make_store(tmp_path / "dirty store")
    cache = tmp_path / "cache with spaces"
    monkeypatch.setitem(GIT_ENV, "XDG_CACHE_HOME", str(cache))
    base = store / "packs/widgets"
    put(base, "env/runtime.lock", "known dependencies")
    manifest = base / "PACK.toml"
    with manifest.open("a") as f:
        f.write('''
[types.measurements]
description = "One measurement per widget."
format = "csv"
schema = "schemas/measurements.json"
[types.report]
description = "A short summary."
format = "text"
[transforms.summarize]
environment_recipe = "env/runtime.lock"
description = "Summarize a batch"
path = "tools/summarize"
needs = ["python3"]
evidence = ["wid-meas-001"]
[transforms.summarize.inputs.samples]
type = "measurements"
description = "Source rows"
[transforms.summarize.inputs.note]
type = "report"
optional = true
[transforms.summarize.outputs.summary]
type = "report"
description = "Result"
[transforms.summarize.params.title]
type = "string"
description = "Report heading"
[transforms.summarize.params.verbose]
type = "boolean"
description = "Include details"
default = false
[tools.upload]
description = "Upload a summary"
path = "tools/summarize"
needs = []
effects = [{kind = "network", target = "example.invalid", when = "publishing"}]
reproducible = true
repeat = "unsafe"
''')
    schema = json.dumps({"$schema": "https://datapackage.org/profiles/2.0/tableschema.json",
                         "fields": [{"name": "measurement", "type": "integer"}]})
    put(base, "schemas/measurements.json", schema)
    sentinel = tmp_path / "was run"
    script = f"""#!{sys.executable}
from pathlib import Path
import sys
Path({str(sentinel)!r}).touch()
args = dict(zip(sys.argv[1::2], sys.argv[2::2], strict=True))
assert args["--verbose"] == "false"
(Path(args["--out"]) / "summary.txt").write_text(args["--title"])
"""
    put(base, "tools/summarize", script).chmod(0o755)
    put(base, "cases/summarize/one/inputs/samples.csv", "measurement\n1\n")
    put(base, "cases/summarize/one/params.toml", 'title="My report"\n')
    put(base, "cases/summarize/one/expected/summary.txt", "My report")
    declared_pin = commit_all(store, "typed signatures")
    check = lore(store, "pack", "check", base)
    assert check.returncode == 0, check.stderr
    assert b"transform summarize: declared" in check.stdout
    assert not sentinel.exists()

    passed = lore(store, "pack", "exercise", base, "summarize")
    assert passed.returncode == 0, passed.stderr
    assert sentinel.exists()
    sentinel.unlink()
    with (base / "builds/quick/BUILD.toml").open("ab") as build:
        build.write(passed.stdout)
    commit_all(store, "record the successful case")

    put(base, "schemas/measurements.json", "dirty schema")
    put(base, "tools/summarize", "dirty executable").chmod(0o644)
    load = lore(store, "specialist", "load", "widgets", "--at", "HEAD", "--store", store)
    assert load.returncode == 0, load.stderr
    index = load.stdout.decode().splitlines()
    assert "transforms:" in index and "tools:" in index
    assert next(s for s in index if s.startswith("- summarize:")).endswith("exercised")
    assert "no effects" in next(s for s in index if s.startswith("- count-widgets:"))
    assert "not reproducible" in next(s for s in index if s.startswith("- count-widgets:"))
    assert "network" in next(s for s in index if s.startswith("- upload:"))
    assert "schema" in next(s for s in index if s.startswith("- measurements:"))
    assert "no schema" in next(s for s in index if s.startswith("- report:"))

    def pull(option, name):
        cmd = shlex.split(next(s for s in index if f"{option} widgets/{name}" in s))
        result = lore(store, *cmd[1:])
        assert result.returncode == 0, result.stderr
        return result.stdout.decode()

    signature = pull("--transform", "summarize")
    usage = next(s.removeprefix("usage: ") for s in signature.splitlines() if s.startswith("usage: "))
    executable, *argv = shlex.split(usage)
    assert Path(executable).is_relative_to(cache) and Path(executable).read_text() == script
    exported_recipe = Path(executable).parents[1] / "env/runtime.lock"
    assert f"environment recipe: {exported_recipe}" in signature
    assert exported_recipe.read_text() == "known dependencies"
    exported_schema = Path(executable).parents[1] / "schemas/measurements.json"
    assert str(exported_schema) in signature and exported_schema.read_text() == schema
    for detail in ("--samples PATH (required)", "measurements", "Source rows", "One measurement per widget.",
                   "csv", "--note PATH (optional)", "A short summary.", "no schema", "DIR/summary.txt",
                   "Result", "--title", "string", "Report heading", "--verbose VALUE", "boolean",
                   "Include details", "default false", "needs: python3", "evidence: wid-meas-001", "status: exercised"):
        assert detail in signature
    effectful = pull("--tool", "upload")
    for detail in ("network", "example.invalid", "publishing", "repeat: unsafe", "reproducible: true", "status: declared"):
        assert detail in effectful
    assert not sentinel.exists()

    output = tmp_path / "direct output"
    output.mkdir()
    case = base / "cases/summarize/one"
    values = {"PATH": str(case / "inputs/samples.csv"), "VALUE": "My report", "DIR": str(output)}
    result = subprocess.run([executable, *(values.get(arg, arg) for arg in argv)],
                            env=GIT_ENV, cwd=tmp_path, capture_output=True)
    assert result.returncode == 0, result.stderr
    assert (output / "summary.txt").read_bytes() == (case / "expected/summary.txt").read_bytes()

    command = shlex.split(next(s for s in index if "--transform widgets/summarize" in s))
    command[command.index("--at") + 1] = declared_pin
    stale = lore(store, *command[1:])
    assert stale.returncode == 1 and b"run load again" in stale.stderr


def test_wrapped_tool_index_pull_and_exercised_status(tmp_path, monkeypatch):
    store = make_store(tmp_path / "store")
    cache = tmp_path / "cache"
    monkeypatch.setitem(GIT_ENV, "XDG_CACHE_HOME", str(cache))
    base = store / "packs/widgets"
    with (base / "sources.toml").open("a") as f:
        f.write('''
[extra-lib]
kind = "software"
title = "Extra"
package = "extra"
version = "2.5"
document = "Extra manual"
''')
    with (base / "PACK.toml").open("a") as f:
        f.write('''
[types.cel]
description = "CEL directory."
format = "directory"
[types.report]
description = "HTML report directory."
format = "directory"
[tools.qc-report]
description = "Render QC report."
path = "tools/qc_report"
needs = []
evidence = ["wid-meas-001"]
reproducible = false
repeat = "safe"
[tools.qc-report.inputs.arrays]
type = "cel"
[tools.qc-report.outputs.report]
type = "report"
[[tools.qc-report.wraps]]
step = "read"
library = "manual"
call = "w::read"
takes = { path = "arrays" }
[[tools.qc-report.wraps]]
step = "render"
library = "manual"
call = "w::render"
takes = { data = "read", outdir = "report" }
fixes = { force = "FALSE" }
[[tools.qc-report.effects]]
kind = "writes"
target = "temp dir"
by = "render"
[[tools.qc-report.effects]]
kind = "reads"
target = "local fallback"
when = "fallback"
by = "script"
[transforms.clean]
description = "Clean data."
path = "tools/qc_report"
needs = []
[transforms.clean.inputs.arrays]
type = "cel"
[transforms.clean.outputs.report]
type = "report"
[[transforms.clean.wraps]]
step = "norm"
library = "manual"
call = "w::norm"
takes = { x = "arrays" }
output = "report"
''')
    tool_sentinel = tmp_path / "tool-ran"
    check_sentinel = tmp_path / "check-ran"
    put(base, "tools/qc_report", f"""#!{sys.executable}
from pathlib import Path
import sys
Path({str(tool_sentinel)!r}).touch()
if sys.argv[1:] == ["--versions"]:
    print("manual 1")
    print("extra-lib 2.5")
    sys.exit(0)
args = dict(zip(sys.argv[1::2], sys.argv[2::2], strict=True))
out = Path(args["--out"]) / "report"
out.mkdir()
(out / "index.html").write_text("<html>ok</html>")
""").chmod(0o755)
    put(base, "cases/qc-report/basic/inputs/arrays/a.cel", "cel")
    put(base, "cases/qc-report/basic/check", f"""#!{sys.executable}
from pathlib import Path
import sys
Path({str(check_sentinel)!r}).touch()
assert "ok" in (Path(sys.argv[2]) / "report/index.html").read_text()
""").chmod(0o755)
    commit_all(store, "wrapped tool declared")

    check_before = lore(store, "pack", "check", base)
    assert check_before.returncode == 0, check_before.stderr
    assert b"tool qc-report: declared" in check_before.stdout
    assert not tool_sentinel.exists() and not check_sentinel.exists()

    exercised = lore(store, "pack", "exercise", base, "qc-report")
    assert exercised.returncode == 0, exercised.stderr
    assert tool_sentinel.exists() and check_sentinel.exists()
    tool_sentinel.unlink()
    check_sentinel.unlink()
    with (base / "builds/quick/BUILD.toml").open("ab") as build:
        build.write(b"\n" + exercised.stdout)
    commit_all(store, "record exercised wrapped tool")

    check_after = lore(store, "pack", "check", base)
    assert check_after.returncode == 0, check_after.stderr
    assert b"tool qc-report: exercised" in check_after.stdout

    load = lore(store, "specialist", "load", "widgets", "--at", "HEAD", "--store", store)
    assert load.returncode == 0, load.stderr
    index = load.stdout.decode().splitlines()
    assert next(s for s in index if s.startswith("- qc-report:")).endswith("exercised")

    def pull(option, name):
        cmd = shlex.split(next(s for s in index if f"{option} widgets/{name}" in s))
        result = lore(store, *cmd[1:])
        assert result.returncode == 0, result.stderr
        return result.stdout.decode()

    tool_pull = pull("--tool", "qc-report")
    for detail in (
        "wraps:",
        "step read: w::read (library manual: w 1)",
        "takes path=arrays",
        "step render: w::render (library manual: w 1)",
        "takes data=read, outdir=report",
        "fixes force=FALSE",
        "effect: writes temp dir (every run; by render)",
        "effect: reads local fallback (when fallback; by script)",
        "status: exercised",
    ):
        assert detail in tool_pull

    transform_pull = pull("--transform", "clean")
    assert "wraps:" in transform_pull
    assert "step norm: w::norm (library manual: w 1)" in transform_pull
    assert "output report" in transform_pull
    assert not tool_sentinel.exists() and not check_sentinel.exists()
