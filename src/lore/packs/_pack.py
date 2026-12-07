"""Validate a pack's manifest, evidence, build records and declared files."""
from dataclasses import dataclass
from pathlib import PurePosixPath

from . import _cases, _flows, _format
from ._callables import Callable, parse_callables
from ._types import PackType, parse_types
from ._errors import PackError
from ._reader import relative
from ._sources import Source, parse_sources
from ._statements import Topic, parse_topic, statement_digest


@dataclass(frozen=True)
class Pack:
    name: str
    description: str
    sources: dict[str, Source]
    topics: tuple[Topic, ...]
    skills: dict[str, str]
    flows: dict[str, str]
    types: dict[str, PackType]
    transforms: dict[str, Callable]
    tools: dict[str, Callable]
    cases: dict[str, list[_cases.Case]]
    digests: dict[str, str]
    exercised: set[str]
    builds: tuple[str, ...]


def _build_errors(row, where, files, sources):
    def issue(key):
        return f"{where}: missing or invalid {key}"
    for key in ("exclusions", "gaps", "read"):
        if not _format.strings(row.get(key)):
            yield issue(key)
    if not _format.string(row.get("strategy")):
        yield issue("strategy")
    before = row.get("before")
    if before != "none" and not (isinstance(before, str) and _format.COMMIT.fullmatch(before)):
        yield issue("before")
    if type(row.get("exclusions_kept")) is not bool:
        yield issue("exclusions_kept")
    seed = row.get("seed")
    if not isinstance(seed, dict) or not _format.string(seed.get("prompt")) or not _format.strings(seed.get("sources")):
        yield issue("seed.prompt or seed.sources")
    steps = row.get("steps")
    if not isinstance(steps, list) or not steps:
        yield issue("steps")
    else:
        for i, step in enumerate(steps):
            for key in ("what", "session", "model", "start", "end"):
                if not isinstance(step, dict) or not _format.string(step.get(key)):
                    yield issue(f"steps[{i}].{key}")
    if _format.strings(row.get("read")):
        for key in row["read"]:
            note = f"{where.rsplit('/', 1)[0]}/notes/{key}.md"
            if key not in sources or note not in files:
                yield f"{where}: read {key} requires a known source and {note}"


def _statement_errors(statement, sources):
    ids = {ref.source for ref in statement.refs}
    for key in sorted(ids - sources.keys()):
        yield f"unknown source {key}"
    for key in statement.exercised:
        if key not in sources or sources[key].kind != "analysis":
            yield f"exercised {key} requires an analysis source"
    if statement.check == "reviewed" and ids <= sources.keys():
        if statement.digest != statement_digest(statement, sources):
            yield "review digest differs from the current statement and evidence"
        if all(sources[k].kind in ("analysis", "statement") for k in ids) and not statement.by.startswith("person:"):
            yield "these sources require a person: reviewer"


def _declarations(row, group, where, errors):
    entries = row.get(group, {})
    if not isinstance(entries, dict):
        errors.append(f"{where}: {group} must be a table")
        return
    for key, entry in entries.items():
        if not _format.name(key) or not isinstance(entry, dict) or not _format.string(entry.get("description")):
            errors.append(f"{where}: invalid name or description for {group}.{key}")
            continue
        yield key, entry


def load_pack(reader, base):
    files = set(reader.list(base))
    manifest = f"{base}/PACK.toml"
    errors = []
    def collect(fn, default, *args):
        try:
            return fn(*args)
        except PackError as error:
            errors.append(str(error))
            return default

    def table(path):
        return _format.toml(reader.read(path), path)

    row = collect(table, {}, manifest)
    name = base.rsplit("/", 1)[-1]
    if row.get("name") != name or not _format.name(name):
        errors.append(f"{manifest}: name must match the pack directory {name}")
    if not _format.string(row.get("description")):
        errors.append(f"{manifest}: missing description")
    for key in sorted(row.keys() - {"name", "description", "builds", "skills", "flows", "tools", "types", "transforms"}):
        errors.append(f"{manifest}: unknown key {key}")
    source_path = f"{base}/sources.toml"
    sources = collect(lambda: parse_sources(reader.read(source_path), source_path), {})
    topics, seen = [], set()
    for path in sorted(files):
        part = PurePosixPath(path)
        if part.parent.as_posix() != f"{base}/knowledge" or part.suffix != ".md":
            continue
        topic = collect(lambda: parse_topic(part.stem, reader.read(path), path), None)
        if topic is not None:
            topics.append(topic)
            for s in topic.statements:
                if s.id in seen:
                    errors.append(f"{path}:{s.line}: duplicate statement {s.id}")
                seen.add(s.id)
                errors.extend(f"{path}:{s.line}: {s.id}: {p}" for p in _statement_errors(s, sources))
    skills = {}
    for key, entry in _declarations(row, "skills", manifest, errors):
        skills[key] = entry["description"]
        if f"{base}/skills/{key}/SKILL.md" not in files:
            errors.append(f"{manifest}: missing skills/{key}/SKILL.md")
    for path in files:
        if path.startswith(f"{base}/skills/") and path.endswith("/SKILL.md"):
            skill = path.removeprefix(f"{base}/skills/").removesuffix("/SKILL.md")
            if skill not in skills:
                errors.append(f"{path}: undeclared skill")
    flows = {key: entry["description"] for key, entry in _declarations(row, "flows", manifest, errors)}
    flow_dirs = reader.directories(f"{base}/flows")
    for key in sorted(flow_dirs - flows.keys()):
        errors.append(f"{base}/flows/{key}: undeclared flow")
    trees = set()
    for key in flows:
        directory = f"{base}/flows/{key}"
        if key in skills:
            errors.append(f"{manifest}: flow {key} also declared as a skill")
        if key not in flow_dirs:
            errors.append(f"{directory}: missing flow directory")
            continue
        errors.extend(_flows.evidence_errors(reader, directory, files, seen))
        try:
            _flows.check_render(reader, directory, key, files)
            trees.add((key, reader.tree_id(directory)))
        except PackError as error:
            errors.append(str(error))
    type_declarations = row.get("types", {})
    types = collect(parse_types, {}, reader, base, type_declarations)
    transforms, tools = collect(parse_callables, ({}, {}), reader, base, row, types, seen, sources)
    callables = {**transforms, **tools}
    cases = collect(_cases.load_cases, {}, reader, base, callables, types)
    builds = row.get("builds")
    if not _format.strings(builds):
        errors.append(f"{manifest}: builds must be a list of build ids")
        builds = []
    passes = set()
    exercised_records = []
    for build in builds:
        if not relative(build) or "/" in build:
            errors.append(f"{manifest}: invalid build id {build!r}")
            continue
        path = f"{base}/builds/{build}/BUILD.toml"
        record = collect(table, None, path)
        if record is not None:
            errors.extend(_build_errors(record, path, files, sources))
            passes.update(collect(_flows.passing_trees, (), record, path))
            exercised_records.append((path, collect(_cases.build_records, {}, record, path)))
    for key, tree in sorted(trees - passes):
        errors.append(f"{base}/flows/{key}: no passing build record for tree {tree}")
    if errors:
        raise PackError("\n".join(errors))
    digests = {key: _cases.exercise_digest(reader, base, component, types, type_declarations, sources)
               for key, component in callables.items()}
    exercised = set()
    for path, records in exercised_records:
        for key, entry in records.items():
            if digests.get(key) != entry.digest:
                continue
            component = callables[key]
            if len(entry.runtime) != len(component.needs):
                raise PackError(f"{path}: exercised.{key}.runtime must record one version per need")
            if component.wraps:
                if entry.versions is None:
                    raise PackError(f"{path}: exercised.{key}.versions is required for a wrapped callable")
                wrapped_libs = {step["library"] for step in component.wraps}
                missing = wrapped_libs - entry.versions.keys()
                if missing:
                    raise PackError(f"{path}: exercised.{key}.versions missing wrapped libraries {', '.join(sorted(missing))}")
                if any(lib not in sources or sources[lib].kind != "software"
                       or sources[lib].fields["version"] != version
                       for lib, version in entry.versions.items()):
                    continue
            elif entry.versions is not None:
                raise PackError(f"{path}: exercised.{key}.versions applies only to wrapped callables")
            if any(case.expected is not None or case.check is not None for case in cases[key]):
                exercised.add(key)
    return Pack(name=name, description=row["description"], sources=sources, topics=tuple(topics),
                skills=skills, flows=flows, types=types, transforms=transforms, tools=tools,
                builds=tuple(builds), cases=cases, digests=digests, exercised=exercised)

