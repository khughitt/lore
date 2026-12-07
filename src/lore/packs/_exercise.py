"""Exercise working-pack transform cases and emit pasteable build evidence."""
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory

from ._errors import PackError
from ._pack import load_pack
from ._reader import working_tree


def _entries(path, relative=Path(".")):
    """Yield every directory and regular file, including the root, without following links."""
    mode = path.lstat().st_mode
    if stat.S_ISREG(mode):
        yield relative, path.read_bytes()
    elif stat.S_ISDIR(mode):
        yield relative, None
        for child in sorted(path.iterdir()):
            yield from _entries(child, relative / child.name)
    else:
        raise PackError(f"{path}: expected a regular file or directory")


def _invoke(argv, work, path):
    home = work / "home"
    cwd = work / "cwd"
    home.mkdir()
    cwd.mkdir()
    return subprocess.run(
        argv, cwd=cwd, env={"PATH": path, "HOME": str(home), "LC_ALL": "C", "TZ": "UTC"},
        stdin=subprocess.DEVNULL, capture_output=True,
    )


def _versions(transform, path):
    versions = []
    for need in transform.needs:
        command = shutil.which(need, path=path)
        if command is None:
            raise PackError(f"{transform.name}: missing command {need}")
        with TemporaryDirectory() as tmp:
            try:
                result = _invoke([command, "--version"], Path(tmp), path)
            except OSError as error:
                raise PackError(f"{transform.name}: {need} --version: {error}") from error
        output = result.stdout.strip() or result.stderr.strip()
        if result.returncode or not output:
            raise PackError(f"{transform.name}: {need} --version failed or returned no version")
        try:
            versions.append(output.decode("utf-8"))
        except UnicodeError as error:
            raise PackError(f"{transform.name}: {need} --version is not UTF-8") from error
    return versions


def _case(root, transform, case, work, path):
    argv = [root / transform.path]
    inputs = work / "inputs"
    inputs.mkdir()
    for name, fixture in case.inputs.items():
        target = inputs / Path(fixture).name
        for relative, data in _entries(root.parent / fixture):
            dest = target / relative
            if data is None:
                dest.mkdir()
            else:
                dest.write_bytes(data)
        argv.extend((f"--{name}", target))
    for name, param in transform.params.items():
        if name not in case.params and "default" not in param:
            continue
        value = case.params[name] if name in case.params else param["default"]
        argv.extend((f"--{name}", str(value).lower() if isinstance(value, bool) else str(value)))
    out = work / "out"
    out.mkdir()
    argv.extend(("--out", out))

    expected = {Path("."): None}
    if case.expected is not None:
        for fixture in case.expected.values():
            source = root.parent / fixture
            expected.update(_entries(source, Path(source.name)))

    result = _invoke(argv, work, path)
    if result.stdout:
        raise PackError("unexpected output on stdout")
    if case.refuses is not None:
        if result.returncode == 0 or case.refuses.encode() not in result.stderr:
            raise PackError(f"expected a refusal containing {case.refuses!r} on stderr")
        return
    if result.returncode:
        raise PackError(f"exit {result.returncode}: {result.stderr.decode(errors='replace').strip()}")
    actual = dict(_entries(out))
    for name in sorted(actual.keys() | expected.keys()):
        if name not in actual:
            raise PackError(f"missing output {name}")
        if name not in expected:
            raise PackError(f"unexpected output {name}")
        if actual[name] != expected[name]:
            raise PackError(f"output {name} differs from the expected kind or bytes")


def exercise(root, pack, names, env):
    selected = list(dict.fromkeys(names or pack.transforms))
    for name in selected:
        if name not in pack.transforms:
            reason = "is a tool" if name in pack.tools else "unknown transform"
            raise PackError(f"{name}: {reason}")

    root = root.resolve()
    # Relative and empty PATH entries refer to the caller's cwd, even inside a case.
    path = os.pathsep.join(os.path.abspath(p) for p in os.get_exec_path(env))
    passed = {}
    for name in selected:
        transform = pack.transforms[name]
        cases = pack.cases.get(name, ())
        if not cases:
            print(f"{name}: no cases to exercise", file=sys.stderr)
            continue
        versions = _versions(transform, path)
        for case in cases:
            try:
                with TemporaryDirectory() as tmp:
                    _case(root, transform, case, Path(tmp), path)
            except (OSError, PackError, ValueError) as error:
                raise PackError(f"{name}/{case.name}: {error}") from error
        if any(case.expected is not None for case in cases):
            passed[name] = versions
        else:
            print(f"{name}: no successful case with expected outputs", file=sys.stderr)

    blocks = []
    if passed:
        current = load_pack(working_tree(root.parent), root.name)
        for name, versions in passed.items():
            if current.digests.get(name) != pack.digests[name]:
                raise PackError(f"{name}: exercise dependencies changed during the run")
            runtime = json.dumps(versions, ensure_ascii=False).replace("\x7f", "\\u007f")
            blocks.append(f'[exercised.{name}]\ndigest = "{pack.digests[name]}"\nruntime = {runtime}\n')
    return "\n".join(blocks)
