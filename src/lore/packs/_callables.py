"""Validate the declared boundaries of pack-local transforms and tools."""
from dataclasses import dataclass

from . import _format
from ._errors import PackError
from ._reader import relative


@dataclass(frozen=True)
class Callable:
    name: str
    kind: str
    description: str
    path: str
    needs: list[str]
    evidence: list[str]
    inputs: dict
    outputs: dict
    params: dict
    effects: list[dict]
    repeat: str | None
    reproducible: bool
    declaration: dict


_PARAM_TYPES = {"string": (str,), "integer": (int,), "number": (int, float), "boolean": (bool,)}


def cli_scalar(value):
    return type(value) in (str, int, float, bool) and not (isinstance(value, str) and "\0" in value)


def argv_value(value):
    return str(value).lower() if isinstance(value, bool) else str(value)


def valid_param(value, kind):
    """Check TOML scalar types, distinguishing booleans from integers."""
    return type(value) in _PARAM_TYPES[kind] and cli_scalar(value)


def _table(value, where):
    if not isinstance(value, dict):
        raise PackError(f"{where}: expected a table")
    return value


def _closed(value, where, required, optional=()):
    _table(value, where)
    missing = required - value.keys()
    if missing:
        raise PackError(f"{where}: missing required keys {', '.join(sorted(missing))}")
    unknown = value.keys() - required - set(optional)
    if unknown:
        raise PackError(f"{where}: unknown keys {', '.join(sorted(unknown))}")


def _text(value, where):
    if not _format.string(value):
        raise PackError(f"{where}: expected nonempty text")


def _signature(row, where, types):
    arguments = {}
    taken = {"out", "versions"}
    for role in ("inputs", "outputs", "params"):
        entries = _table(row.get(role, {}), f"{where}.{role}")
        for name, entry in entries.items():
            location = f"{where}.{role}.{name}"
            if not _format.name(name):
                raise PackError(f"{location}: invalid name")
            if name in taken:
                raise PackError(f"{location}: reserved or duplicate name")
            taken.add(name)
            if role == "params":
                _closed(entry, location, {"type", "description"}, {"default"})
                kind = entry["type"]
                if not isinstance(kind, str) or kind not in _PARAM_TYPES:
                    raise PackError(f"{location}: unknown parameter type {kind!r}")
                if "default" in entry and not valid_param(entry["default"], kind):
                    raise PackError(f"{location}: default must be a {kind}")
            else:
                optional = {"description", "optional"} if role == "inputs" else {"description"}
                _closed(entry, location, {"type"}, optional)
                kind = entry["type"]
                if not _format.name(kind) or kind not in types:
                    raise PackError(f"{location}: unknown pack type {kind!r}")
                if "optional" in entry and type(entry["optional"]) is not bool:
                    raise PackError(f"{location}.optional: expected a boolean")
            if "description" in entry:
                _text(entry["description"], f"{location}.description")
        arguments[role] = entries
    return arguments


def _check_tool(row, location):
    if type(row["reproducible"]) is not bool:
        raise PackError(f"{location}.reproducible: expected a boolean")
    effects = row["effects"]
    if not isinstance(effects, list):
        raise PackError(f"{location}.effects: expected an array of effect tables")
    for index, effect in enumerate(effects):
        where = f"{location}.effects[{index}]"
        _closed(effect, where, {"kind", "target"}, {"when"})
        if effect["kind"] not in ("reads", "writes", "network"):
            raise PackError(f"{where}.kind: expected reads, writes or network")
        _text(effect["target"], f"{where}.target")
        if "when" in effect:
            _text(effect["when"], f"{where}.when")
    if effects or "repeat" in row:
        if row.get("repeat") not in ("safe", "unsafe"):
            raise PackError(f"{location}.repeat: expected safe or unsafe")
    if not effects and row["reproducible"]:
        raise PackError(f"{location}: declare an effect-free reproducible callable as a transform")


def _parse(reader, base, name, kind, row, types, statement_ids):
    where = f"{base}/PACK.toml: {kind}s.{name}"
    if not _format.name(name):
        raise PackError(f"{where}: invalid callable name")
    required = {"description", "needs", "path"}
    optional = {"evidence", "inputs", "outputs", "params"}
    if kind == "tool":
        required.update(("effects", "reproducible"))
        optional.add("repeat")
    _closed(row, where, required, optional)
    _text(row["description"], f"{where}.description")
    path = row["path"]
    if not _format.string(path) or not relative(path) or not path.startswith("tools/"):
        raise PackError(f"{where}.path: expected a file under tools/, got {path!r}")
    if not reader.executable(f"{base}/{path}"):
        raise PackError(f"{where}.path: {path} must be a regular executable file")
    needs = row["needs"]
    if not _format.strings(needs) or any(not relative(n) or "/" in n for n in needs):
        raise PackError(f"{where}.needs: expected a list of command names on PATH")
    evidence = row.get("evidence", [])
    if not _format.strings(evidence):
        raise PackError(f"{where}.evidence: expected a list of statement IDs")
    for statement in evidence:
        if statement not in statement_ids:
            raise PackError(f"{where}.evidence: unknown statement {statement}")
    if kind == "tool":
        _check_tool(row, where)
    return Callable(name=name, kind=kind, description=row["description"], path=path,
                    needs=needs, evidence=evidence, **_signature(row, where, types),
                    effects=row.get("effects", []), repeat=row.get("repeat"),
                    reproducible=row.get("reproducible", True), declaration=row)


def parse_callables(reader, base, row, types, statement_ids):
    transforms, tools = {}, {}
    for kind, target in (("transform", transforms), ("tool", tools)):
        group = kind + "s"
        entries = _table(row.get(group, {}), f"{base}/PACK.toml: {group}")
        for name, entry in entries.items():
            if name in transforms:
                raise PackError(f"{base}/PACK.toml: duplicate callable {name} in tools and transforms")
            target[name] = _parse(reader, base, name, kind, entry, types, statement_ids)
    return transforms, tools
