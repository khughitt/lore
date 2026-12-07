"""Check callable cases in the selected tree and recognize exact-byte exercise evidence."""
from dataclasses import dataclass
from hashlib import sha256
import json
import math
import re

from . import _format
from ._callables import valid_param
from ._errors import PackError
from ._types import filename, validate_value


@dataclass(frozen=True)
class Case:
    name: str
    inputs: dict
    params: dict
    expected: dict | None
    refuses: str | None


def _children(reader, path):
    """Include direct files and directories, even untracked empty directories."""
    prefix = path + "/"
    return reader.directories(path) | {
        entry[len(prefix):].split("/", 1)[0] for entry in reader.list(path)
        if entry.startswith(prefix)
    }


def _require_kind(reader, path, kind):
    if reader.kind(path) != kind:
        raise PackError(f"{path}: expected a {kind}")


def _check_directory_port(reader, path):
    # A script can observe empty directories on disk but Git cannot store them.
    if not reader.list(path):
        raise PackError(f"{path}: empty directory cannot be represented in Git")
    for child in reader.directories(path):
        _check_directory_port(reader, f"{path}/{child}")


def _ports(reader, path, ports, types, required, check_values):
    if reader.kind(path) is not None:
        _require_kind(reader, path, "directory")
    names = {filename(name, types[port["type"]]): name for name, port in ports.items()}
    values = {}
    for entry in sorted(_children(reader, path)):
        if entry not in names:
            raise PackError(f"{path}/{entry}: unknown port filename")
        name = names[entry]
        port_type = types[ports[name]["type"]]
        value = f"{path}/{entry}"
        if port_type.format == "directory":
            _require_kind(reader, value, "directory")
            _check_directory_port(reader, value)
        else:
            _require_kind(reader, value, "file")
        if check_values:
            validate_value(reader, value, port_type)
        values[name] = value
    missing = required - values.keys()
    if missing:
        raise PackError(f"{path}: missing {', '.join(sorted(missing))}")
    return values


def _params(reader, path, params, success):
    if reader.kind(path) is None:
        values = {}
    else:
        _require_kind(reader, path, "file")
        values = _format.toml(reader.read(path), path)
    for key, value in values.items():
        if key not in params:
            raise PackError(f"{path}: unknown parameter {key}")
        if type(value) not in (str, int, float, bool) or (isinstance(value, str) and "\0" in value):
            raise PackError(f"{path}: {key} requires a scalar command-line value")
        if success and not valid_param(value, params[key]["type"]):
            raise PackError(f"{path}: {key} requires a value of type {params[key]['type']}")
    if success:
        for name, param in params.items():
            if "default" not in param and name not in values:
                raise PackError(f"{path}: missing required parameter {name}")
    return values


def _refusal(reader, path):
    _require_kind(reader, path, "file")
    try:
        lines = reader.read(path).decode("utf-8").splitlines()
    except UnicodeError as error:
        raise PackError(f"{path}: expected UTF-8 text") from error
    if len(lines) != 1 or not lines[0].strip():
        raise PackError(f"{path}: expected one nonempty line of stderr")
    return lines[0]


def _case(reader, path, name, component, types):
    _require_kind(reader, path, "directory")
    entries = _children(reader, path)
    extras = entries - {"inputs", "params.toml", "expected", "refuses"}
    if extras:
        raise PackError(f"{path}: unknown entries {', '.join(sorted(extras))}")
    if len(entries & {"expected", "refuses"}) != 1:
        raise PackError(f"{path}: expected exactly one of expected/ and refuses")
    success = "expected" in entries
    required = {key for key, port in component.inputs.items() if success and not port.get("optional")}
    inputs = _ports(reader, path + "/inputs", component.inputs, types, required, success)
    params = _params(reader, path + "/params.toml", component.params, success)
    if success:
        expected = _ports(reader, path + "/expected", component.outputs, types, set(component.outputs), True)
        if not expected:
            raise PackError(f"{path}/expected: empty directory cannot be represented in Git")
        return Case(name, inputs, params, expected, None)
    return Case(name, inputs, params, None, _refusal(reader, path + "/refuses"))


def load_cases(reader, base, callables, types):
    cases = {name: [] for name in callables}
    root = f"{base}/cases"
    if reader.kind(root) is None:
        return cases
    _require_kind(reader, root, "directory")
    for name in sorted(_children(reader, root)):
        path = f"{root}/{name}"
        if name not in callables:
            raise PackError(f"{path}: cases for undeclared callable")
        _require_kind(reader, path, "directory")
        for case in sorted(_children(reader, path)):
            cases[name].append(_case(reader, f"{path}/{case}", case, callables[name], types))
    return cases


def _digest_declaration(component):
    # TOML special floats are valid numeric defaults but have no JSON number form.
    overrides = {}
    for name, param in component.params.items():
        value = param.get("default")
        if isinstance(value, float) and not math.isfinite(value):
            overrides[name] = {**param, "default": {"$float": str(value)}}
    if overrides:
        return {**component.declaration, "params": {**component.params, **overrides}}
    return component.declaration


def exercise_digest(reader, base, component, types, type_declarations):
    referenced = {port["type"] for ports in (component.inputs, component.outputs) for port in ports.values()}
    paths = {component.path}
    paths.update(types[name].schema for name in referenced if types[name].schema is not None)
    paths.update(path.removeprefix(base + "/") for path in reader.list(f"{base}/cases/{component.name}"))
    record = {
        "kind": component.kind, "name": component.name, "declaration": _digest_declaration(component),
        "types": {name: type_declarations[name] for name in referenced},
        "files": [[path, sha256(reader.read(f"{base}/{path}")).hexdigest()] for path in sorted(paths)],
    }
    data = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    try:
        return sha256(data.encode("utf-8")).hexdigest()
    except UnicodeEncodeError as error:
        raise PackError(f"{base}: {component.name} has a non-UTF-8 exercise dependency") from error


def build_records(record, path):
    entries = record.get("exercised", {})
    if not isinstance(entries, dict):
        raise PackError(f"{path}: exercised must be a table")
    records = {}
    for name, entry in entries.items():
        where = f"{path}: exercised.{name}"
        if not _format.name(name) or not isinstance(entry, dict) or set(entry) != {"digest", "runtime"}:
            raise PackError(f"{where}: expected a named table with digest and runtime")
        digest = entry["digest"]
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise PackError(f"{where}.digest: expected a lowercase SHA-256 digest")
        if not _format.strings(entry["runtime"]):
            raise PackError(f"{where}.runtime: expected a list of nonempty version strings")
        records[name] = (digest, tuple(entry["runtime"]))
    return records
