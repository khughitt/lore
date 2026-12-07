"""Check callable cases in the selected tree and recognize exact-byte exercise evidence."""
from dataclasses import dataclass
from hashlib import sha256
import json
import math
import re

from . import _format
from ._callables import cli_scalar, valid_param
from ._errors import PackError
from ._types import filename, validate_value


@dataclass(frozen=True)
class Case:
    name: str
    inputs: dict
    params: dict
    expected: dict | None
    refuses: str | None
    check: str | None = None


@dataclass(frozen=True)
class ExercisedRecord:
    digest: str
    runtime: tuple[str, ...]
    versions: dict[str, str] | None = None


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
        if not cli_scalar(value):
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
    if "check" in entries and component.kind != "tool":
        raise PackError(f"{path}/check: check assertions apply only to tools; transforms use expected/")
    allowed = {"inputs", "params.toml", "expected", "refuses", "check"} if component.kind == "tool" else {
        "inputs", "params.toml", "expected", "refuses"}
    extras = entries - allowed
    if extras:
        raise PackError(f"{path}: unknown entries {', '.join(sorted(extras))}")
    outcomes = entries & ({"expected", "refuses", "check"} if component.kind == "tool" else {"expected", "refuses"})
    if len(outcomes) != 1:
        options = "expected/, refuses or check" if component.kind == "tool" else "expected/ and refuses"
        raise PackError(f"{path}: expected exactly one of {options}")
    success = "expected" in entries or "check" in entries
    required = {key for key, port in component.inputs.items() if success and not port.get("optional")}
    inputs = _ports(reader, path + "/inputs", component.inputs, types, required, success)
    params = _params(reader, path + "/params.toml", component.params, success)
    if "expected" in entries:
        expected = _ports(reader, path + "/expected", component.outputs, types, set(component.outputs), True)
        if not expected:
            raise PackError(f"{path}/expected: empty directory cannot be represented in Git")
        return Case(name, inputs, params, expected, None, None)
    if "check" in entries:
        check_path = path + "/check"
        if not reader.executable(check_path):
            raise PackError(f"{check_path}: check must be a regular executable file")
        return Case(name, inputs, params, None, None, check_path)
    return Case(name, inputs, params, None, _refusal(reader, path + "/refuses"), None)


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


def exercise_digest(reader, base, component, types, type_declarations, sources):
    referenced = {port["type"] for ports in (component.inputs, component.outputs) for port in ports.values()}
    paths = {component.path}
    if "environment_recipe" in component.declaration:
        paths.add(component.declaration["environment_recipe"])
    paths.update(types[name].schema for name in referenced if types[name].schema is not None)
    paths.update(path.removeprefix(base + "/") for path in reader.list(f"{base}/cases/{component.name}"))
    record = {
        "kind": component.kind, "name": component.name, "declaration": _digest_declaration(component),
        "types": {name: type_declarations[name] for name in referenced},
        "files": [[path, sha256(reader.read(f"{base}/{path}")).hexdigest()] for path in sorted(paths)],
    }
    wrapped = sorted({step["library"] for step in component.wraps})
    if wrapped:
        record["libraries"] = {
            lib: {"id": sources[lib].id, "kind": sources[lib].kind,
                  "title": sources[lib].title, "fields": sources[lib].fields}
            for lib in wrapped
        }
    data = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    try:
        return sha256(data.encode("utf-8")).hexdigest()
    except UnicodeEncodeError as error:
        raise PackError(f"{base}: {component.name} has a non-UTF-8 exercise dependency") from error


def check_docker_image_id(value, where):
    if not isinstance(value, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", value):
        raise PackError(f"{where}.docker_image_id: expected sha256: followed by 64 lowercase hex digits")


def build_records(record, path):
    entries = record.get("exercised", {})
    if not isinstance(entries, dict):
        raise PackError(f"{path}: exercised must be a table")
    records = {}
    for name, entry in entries.items():
        where = f"{path}: exercised.{name}"
        if (not _format.name(name) or not isinstance(entry, dict)
                or not ({"digest", "runtime"} <= entry.keys() <= {"digest", "runtime", "versions", "docker_image_id"})):
            raise PackError(f"{where}: expected a named table with digest, runtime and optional versions or docker_image_id")
        digest = entry["digest"]
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise PackError(f"{where}.digest: expected a lowercase SHA-256 digest")
        if not _format.strings(entry["runtime"]):
            raise PackError(f"{where}.runtime: expected a list of nonempty version strings")
        if "docker_image_id" in entry:
            check_docker_image_id(entry["docker_image_id"], where)
        versions = None
        if "versions" in entry:
            raw_versions = entry["versions"]
            if (not isinstance(raw_versions, dict) or not raw_versions
                    or not all(_format.name(k) and _format.string(v) for k, v in raw_versions.items())):
                raise PackError(f"{where}.versions: expected a nonempty table mapping source IDs to versions")
            versions = dict(raw_versions)
        records[name] = ExercisedRecord(digest, tuple(entry["runtime"]), versions)
    return records
