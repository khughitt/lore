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
