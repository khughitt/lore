"""Exercise working-pack callable cases and emit pasteable build evidence."""
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory

from ._callables import argv_value
from ._cases import check_docker_image_id
from ._errors import PackError
from ._pack import load_pack
from ._reader import working_tree
from ._types import filename, validate_value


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


def _versions(component, path):
    versions = []
    for need in component.needs:
        command = shutil.which(need, path=path)
        if command is None:
            raise PackError(f"{component.name}: missing command {need}")
        with TemporaryDirectory() as tmp:
            try:
                result = _invoke([command, "--version"], Path(tmp), path)
            except OSError as error:
                raise PackError(f"{component.name}: {need} --version: {error}") from error
        output = result.stdout.strip() or result.stderr.strip()
        if result.returncode or not output:
            raise PackError(f"{component.name}: {need} --version failed or returned no version")
        try:
            versions.append(output.decode("utf-8"))
        except UnicodeError as error:
            raise PackError(f"{component.name}: {need} --version is not UTF-8") from error
    return versions


def _library_versions(root, component, sources, path):
    with TemporaryDirectory() as tmp:
        try:
            result = _invoke([root / component.path, "--versions"], Path(tmp), path)
        except OSError as error:
            raise PackError(f"{component.name}: --versions: {error}") from error
    if result.returncode:
        detail = result.stderr.decode(errors="replace").strip()
        raise PackError(f"{component.name}: --versions failed (exit {result.returncode})"
                        + (f": {detail}" if detail else ""))
    try:
        lines = result.stdout.decode("utf-8").splitlines()
    except UnicodeError as error:
        raise PackError(f"{component.name}: --versions output is not UTF-8") from error
    if not lines:
        raise PackError(f"{component.name}: --versions returned no library versions")
    reported = {}
    for line in lines:
        parts = line.strip().split(None, 1)
        if len(parts) != 2 or not parts[1].strip():
            raise PackError(f"{component.name}: --versions line {line!r}: expected '<source-id> <version>'")
        source_id, installed = parts[0], parts[1].strip()
        if source_id in reported:
            raise PackError(f"{component.name}: --versions reported {source_id} more than once")
        if source_id not in sources or sources[source_id].kind != "software":
            raise PackError(f"{component.name}: --versions reported {source_id!r}, which is not a software source")
        expected = sources[source_id].fields["version"]
        if installed != expected:
            raise PackError(
                f"{component.name}: --versions reported {source_id} {installed!r}, expected {expected!r}")
        reported[source_id] = installed
    wrapped = {step["library"] for step in component.wraps}
    missing = wrapped - reported.keys()
    if missing:
        raise PackError(f"{component.name}: --versions missing wrapped libraries {', '.join(sorted(missing))}")
    return reported


def _check_outputs(component, types, out):
    expected_names = {filename(name, types[port["type"]]): name
                      for name, port in component.outputs.items()}
    actual_names = {child.name for child in out.iterdir()}
    for entry in sorted(actual_names | expected_names.keys()):
        if entry not in actual_names:
            raise PackError(f"missing output {entry}")
        if entry not in expected_names:
            raise PackError(f"unexpected output {entry}")
    out_reader = working_tree(out)
    for entry, port_name in sorted(expected_names.items()):
        validate_value(out_reader, entry, types[component.outputs[port_name]["type"]])


def _case(root, component, case, types, work, path):
    argv = [root / component.path]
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
    for name, param in component.params.items():
        if name not in case.params and "default" not in param:
            continue
        value = case.params[name] if name in case.params else param["default"]
        argv.extend((f"--{name}", argv_value(value)))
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
    if case.check is not None:
        _check_outputs(component, types, out)
        check_work = work / "check"
        check_work.mkdir()
        checked = _invoke([root.parent / case.check, "--out", out], check_work, path)
        if checked.returncode:
            detail = (checked.stderr or checked.stdout).decode(errors="replace").strip()
            raise PackError(f"check failed (exit {checked.returncode})" + (f": {detail}" if detail else ""))
        return
    actual = dict(_entries(out))
    for name in sorted(actual.keys() | expected.keys()):
        if name not in actual:
            raise PackError(f"missing output {name}")
        if name not in expected:
            raise PackError(f"unexpected output {name}")
        if actual[name] != expected[name]:
            raise PackError(f"output {name} differs from the expected kind or bytes")


def _toml_string(value):
    return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007f")


def exercise(root, pack, names, env, docker_image_id=None):
    if docker_image_id is not None:
        check_docker_image_id(docker_image_id, "exercise")
    callables = {**pack.transforms, **pack.tools}
    selected = list(dict.fromkeys(names or callables))
    for name in selected:
        if name not in callables:
            raise PackError(f"{name}: unknown callable")

    root = root.resolve()
    # Relative and empty PATH entries refer to the caller's cwd, even inside a case.
    path = os.pathsep.join(os.path.abspath(p) for p in os.get_exec_path(env))
    passed = {}
    for name in selected:
        component = callables[name]
        cases = pack.cases.get(name, ())
        if not cases:
            print(f"{name}: no cases to exercise", file=sys.stderr)
            continue
        versions = _versions(component, path)
        lib_versions = _library_versions(root, component, pack.sources, path) if component.wraps else None
        for case in cases:
            try:
                with TemporaryDirectory() as tmp:
                    _case(root, component, case, pack.types, Path(tmp), path)
            except (OSError, PackError, ValueError) as error:
                raise PackError(f"{name}/{case.name}: {error}") from error
        if any(case.expected is not None or case.check is not None for case in cases):
            passed[name] = (versions, lib_versions)
        else:
            detail = "expected outputs or check" if component.kind == "tool" else "expected outputs"
            print(f"{name}: no successful case with {detail}", file=sys.stderr)

    blocks = []
    if passed:
        current = load_pack(working_tree(root.parent), root.name)
        for name, (versions, lib_versions) in passed.items():
            if current.digests.get(name) != pack.digests[name]:
                raise PackError(f"{name}: exercise dependencies changed during the run")
            if lib_versions is not None:
                for lib, ver in lib_versions.items():
                    source = current.sources.get(lib)
                    if source is None or source.kind != "software" or source.fields.get("version") != ver:
                        raise PackError(f"{name}: library source {lib} changed during the run")
            runtime = _toml_string(versions)
            block = f'[exercised.{name}]\ndigest = "{pack.digests[name]}"\nruntime = {runtime}\n'
            if lib_versions is not None:
                items = ", ".join(f"{lib} = {_toml_string(ver)}" for lib, ver in sorted(lib_versions.items()))
                block += f"versions = {{ {items} }}\n"
            if docker_image_id is not None:
                block += f'docker_image_id = "{docker_image_id}"\n'
            blocks.append(block)
    return "\n".join(blocks)
