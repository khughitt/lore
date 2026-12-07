"""Synthetic pack store, consuming project, and isolated CLI environment."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

import pytest

BIN = Path(__file__).resolve().parents[2] / "bin/lore"
GIT_ENV = {}


@pytest.fixture(autouse=True)
def isolated_processes(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    for k, v in {
        "PATH": os.defpath, "HOME": str(home), "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "fixture", "GIT_COMMITTER_NAME": "fixture",
        "GIT_AUTHOR_EMAIL": "fixture@example.invalid", "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
    }.items():
        monkeypatch.setitem(GIT_ENV, k, v)


def git(root, *args):
    return subprocess.run(["git", "-C", root, *args], env=GIT_ENV, check=True,
                          capture_output=True, text=True).stdout.strip()


def init(root):
    root.mkdir(exist_ok=True, parents=True)
    git(root, "init", "-q", "-b", "main")
    assert Path(git(root, "rev-parse", "--show-toplevel")) == root.resolve()
    assert Path(git(root, "rev-parse", "--absolute-git-dir")).is_relative_to(root.resolve())
    return root


def commit_all(root, message):
    git(root, "add", "-A")
    git(root, "commit", "-qm", message)
    return git(root, "rev-parse", "HEAD")


def lore(cwd, *args):
    return subprocess.run([BIN, *args], env=GIT_ENV, cwd=cwd, capture_output=True)


def put(root, path, text):
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)
    return target


def write_pack(root, name="widgets"):
    base = root / "packs" / name
    put(base, "PACK.toml", f'''name="{name}"
description="Checking widgets"
builds=["quick"]
[skills.widget-qa]
description="Check a batch"
[tools.count-widgets]
description="Count a batch"
path="tools/count"
needs=[]
effects=[]
reproducible=false
''')
    put(base, "sources.toml", '''[smith2001]
kind="publication"
title="Widths"
doi="10.1000/w"
[manual]
kind="software"
title="Manual"
package="w"
version="1"
document="Widths"
[lab-run-7]
kind="analysis"
title="Run"
project="gadget"
date="2026-01-01"
summary="Measured widgets"
locator="gadget@0123abc:runs/7/report.md"
''')
    source = dict(id="lab-run-7", title="Run", kind="analysis", fields=dict(
        project="gadget", date="2026-01-01", summary="Measured widgets", locator="gadget@0123abc:runs/7/report.md"))
    payload = "Small batches give unstable means.\nlab-run-7\n" + json.dumps(source, separators=(",", ":"), sort_keys=True)
    digest = hashlib.sha256(payload.encode()).hexdigest()
    put(base, "knowledge/measuring.md", f'''# Measuring widgets
## Measurements
- `wid-meas-001` Width is measured at the flange. [src: smith2001; manual] {{check: sourced}}
- `wid-meas-002` Small batches give unstable means. [src: lab-run-7] {{check: reviewed; by: person:alex; date: 2026-01-02; digest: {digest}; exercised: lab-run-7}}
- ? What about humidity?
''')
    put(base, "skills/widget-qa/SKILL.md", "Read checklist.md\n")
    put(base, "skills/widget-qa/checklist.md", "Check widths.\n")
    put(base, "tools/count", "#!/bin/sh\necho counted\n").chmod(0o755)
    put(base, "builds/quick/BUILD.toml", '''strategy="quick"
before="none"
exclusions=[]
exclusions_kept=true
gaps=[]
read=["smith2001"]
[seed]
prompt="Check widgets"
sources=["Widths"]
[[steps]]
what="Read"
session="fixture"
model="fixture"
start="2026-01-01T12:00:00Z"
end="2026-01-01T12:10:00Z"
''')
    put(base, "builds/quick/notes/smith2001.md", "The author measures widths.\n")
    return base


LOCAL_RECIPE = '''name="widget-analyst"
description="Widget analyst"
role="Local gadget role."
local=["docs/widget-notes.md"]
[[include]]
specialist="widgets"
rev="{rev}"
'''


def make_store(root):
    init(root)
    write_pack(root)
    put(root, "specialists/widgets.toml", 'name="widgets"\ndescription="Shared widgets"\nrole="Shared widget role."\n[[packs]]\nname="widgets"\n')
    commit_all(root, "widgets")
    return root


def make_project(root, recipe_text, files=None):
    import tomllib
    init(root)
    put(root, f"specialists/{tomllib.loads(recipe_text)['name']}.toml", recipe_text)
    for path, text in (files or {}).items():
        put(root, path, text)
    return root
