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
    wraps: list[dict] = ()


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


def _check_wraps(wraps, location, sources, inputs, outputs, params):
    if not isinstance(wraps, list) or not wraps:
        raise PackError(f"{location}.wraps: expected a nonempty array of wiring step tables")
    reserved = {"out", "versions", "script"} | inputs.keys() | outputs.keys() | params.keys()
    ports = inputs.keys() | params.keys() | outputs.keys()
    steps = set()
    produced = set()
    for index, entry in enumerate(wraps):
        where = f"{location}.wraps[{index}]"
        _closed(entry, where, {"step", "library", "call"}, {"takes", "fixes", "output"})
        step = entry["step"]
        if not _format.name(step) or step in reserved or step in steps:
            raise PackError(f"{where}.step: invalid, reserved or duplicate step name {step!r}")
        library = entry["library"]
        if not isinstance(library, str) or library not in sources or sources[library].kind != "software":
            raise PackError(f"{where}.library: {library!r} must name a software source")
        _text(entry["call"], f"{where}.call")
        takes = _table(entry.get("takes", {}), f"{where}.takes")
        for arg, target in takes.items():
            _text(arg, f"{where}.takes")
            if not isinstance(target, str) or target not in (ports | steps):
                raise PackError(f"{where}.takes.{arg}: {target!r} must name an input, parameter, output or earlier step")
            if target in outputs:
                produced.add(target)
        fixes = _table(entry.get("fixes", {}), f"{where}.fixes")
        for arg, literal in fixes.items():
            _text(arg, f"{where}.fixes")
            _text(literal, f"{where}.fixes.{arg}")
            if arg in takes:
                raise PackError(f"{where}: upstream argument {arg!r} cannot appear in both takes and fixes")
        if "output" in entry:
            out = entry["output"]
            if not isinstance(out, str) or out not in outputs:
                raise PackError(f"{where}.output: {out!r} must name a declared output")
            produced.add(out)
        steps.add(step)
    uncovered = outputs.keys() - produced
    if uncovered:
        raise PackError(f"{location}.wraps: outputs not covered by any step: {', '.join(sorted(uncovered))}")
    return steps


def _check_tool(row, location, steps):
    if type(row["reproducible"]) is not bool:
        raise PackError(f"{location}.reproducible: expected a boolean")
    effects = row["effects"]
    if not isinstance(effects, list):
        raise PackError(f"{location}.effects: expected an array of effect tables")
    required = {"kind", "target", "by"} if steps else {"kind", "target"}
    for index, effect in enumerate(effects):
        where = f"{location}.effects[{index}]"
        _closed(effect, where, required, {"when"})
        if effect["kind"] not in ("reads", "writes", "network"):
            raise PackError(f"{where}.kind: expected reads, writes or network")
        _text(effect["target"], f"{where}.target")
        if "when" in effect:
            _text(effect["when"], f"{where}.when")
        if steps:
            by = effect["by"]
            if not isinstance(by, str) or (by != "script" and by not in steps):
                raise PackError(f"{where}.by: {by!r} must name a wiring step or 'script'")
    if effects or "repeat" in row:
        if row.get("repeat") not in ("safe", "unsafe"):
            raise PackError(f"{location}.repeat: expected safe or unsafe")
    if not effects and row["reproducible"]:
        raise PackError(f"{location}: declare an effect-free reproducible callable as a transform")


def _parse(reader, base, name, kind, row, types, statement_ids, sources):
    where = f"{base}/PACK.toml: {kind}s.{name}"
    if not _format.name(name):
        raise PackError(f"{where}: invalid callable name")
    required = {"description", "needs", "path"}
    optional = {"evidence", "inputs", "outputs", "params", "wraps", "environment_recipe"}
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
    if "environment_recipe" in row:
        recipe = row["environment_recipe"]
        if not _format.string(recipe) or not relative(recipe) or reader.kind(f"{base}/{recipe}") != "file":
            raise PackError(f"{where}.environment_recipe: expected a regular pack-local file")
    needs = row["needs"]
    if not _format.strings(needs) or any(not relative(n) or "/" in n for n in needs):
        raise PackError(f"{where}.needs: expected a list of command names on PATH")
    evidence = row.get("evidence", [])
    if not _format.strings(evidence):
        raise PackError(f"{where}.evidence: expected a list of statement IDs")
    for statement in evidence:
        if statement not in statement_ids:
            raise PackError(f"{where}.evidence: unknown statement {statement}")
    sig = _signature(row, where, types)
    steps = _check_wraps(row["wraps"], where, sources, sig["inputs"], sig["outputs"], sig["params"]) if "wraps" in row else set()
    if kind == "tool":
        _check_tool(row, where, steps)
    return Callable(name=name, kind=kind, description=row["description"], path=path,
                    needs=needs, evidence=evidence, **sig,
                    effects=row.get("effects", []), repeat=row.get("repeat"),
                    reproducible=row.get("reproducible", True), declaration=row,
                    wraps=row.get("wraps", []))


def parse_callables(reader, base, row, types, statement_ids, sources):
    transforms, tools = {}, {}
    for kind, target in (("transform", transforms), ("tool", tools)):
        group = kind + "s"
        entries = _table(row.get(group, {}), f"{base}/PACK.toml: {group}")
        for name, entry in entries.items():
            if name in transforms:
                raise PackError(f"{base}/PACK.toml: duplicate callable {name} in tools and transforms")
            target[name] = _parse(reader, base, name, kind, entry, types, statement_ids, sources)
    return transforms, tools
