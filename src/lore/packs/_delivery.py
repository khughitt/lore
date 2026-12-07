"""Render the resolved specialist and pull individual pinned items."""
from collections import Counter
import json
import shlex

from ._callables import argv_value
from ._errors import PackError
from ._export import export_pack
from ._statements import Heading, Question
from ._types import filename


def _topic_summary(topic, sources):
    statements = topic.statements
    kinds = Counter(k for s in statements for k in {sources[r.source].kind for r in s.refs})
    sourced = sum(s.check == "sourced" for s in statements)
    exercised = sum(bool(s.exercised) for s in statements)
    counts = ", ".join(f"{k} {n}" for k, n in sorted(kinds.items())) or "none"
    return (f"{topic.title} ({len(statements)} statements: {sourced} sourced, "
            f"{len(statements)-sourced} reviewed, {exercised} exercised; "
            f"by source kind: {counts}; {len(topic.questions)} open questions)")


def _callable_status(pack, name):
    return "exercised" if name in pack.exercised else "declared"


def _tool_summary(pack, name, tool):
    kinds = ", ".join(dict.fromkeys(effect["kind"] for effect in tool.effects))
    details = [tool.description, kinds or "no effects"]
    if not tool.reproducible:
        details.append("not reproducible")
    return " — ".join([*details, _callable_status(pack, name)])


def _wrap_line(step, sources):
    source = sources[step["library"]]
    lib = f"{step['library']}: {source.fields['package']} {source.fields['version']}"
    parts = []
    if step.get("takes"):
        parts.append("takes " + ", ".join(f"{k}={v}" for k, v in step["takes"].items()))
    if step.get("fixes"):
        parts.append("fixes " + ", ".join(f"{k}={v}" for k, v in step["fixes"].items()))
    if "output" in step:
        parts.append(f"output {step['output']}")
    suffix = " — " + "; ".join(parts) if parts else ""
    return f"- step {step['step']}: {step['call']} (library {lib}){suffix}"


def load_text(resolution, store_override=None):
    r = resolution
    origin = f"shared at {r.shared_at}" if r.shared_at else "local"
    lines = [f"specialist: {r.name} ({origin})", f"resolution: {r.id}",
             "pin: packs are delivered exactly at the revisions below; local files are read from the working tree and are not covered by the pin"]
    lines.extend(f"pack: {p.name} commit {p.commit} tree {p.tree}" for p in r.packs)
    lines.extend(f"local: {f.path} sha256 {f.sha256}" for f in r.local)
    if r.includes:
        lines.append("includes: " + ", ".join(f"{i.name} at {i.commit}" for i in r.includes))
    lines.extend(["", "## Role", r.role])
    if r.local:
        lines.extend(["", "## Local layer"])
        for f in r.local:
            lines.extend(["### " + f.path, f.text.rstrip("\n")])
    lines.extend(["", "## Index"])
    cmd = ["lore", "specialist", "show", r.name]
    if r.shared_at:
        cmd.extend(["--at", r.shared_at])
    cmd.extend(["--resolution", r.id])
    if store_override is not None:
        cmd.extend(["--store", str(store_override)])
    pulls = []
    for pinned in r.packs:
        p = pinned.pack
        lines.append(f"### {p.name}: {p.description}")
        if p.types:
            lines.append("types:")
            for name, item in p.types.items():
                schema = "with schema" if item.schema else "no schema"
                lines.append(f"- {name}: {item.description} ({item.format}, {schema})")
        for group, option, items in [
            ("topics", "--topic", [(t.name, _topic_summary(t, p.sources)) for t in p.topics]),
            ("skills", "--skill", p.skills.items()),
            ("flows", "--flow", p.flows.items()),
            ("transforms", "--transform", [
                (name, f"{item.description} — {_callable_status(p, name)}")
                for name, item in p.transforms.items()
            ]),
            ("tools", "--tool", [(name, _tool_summary(p, name, tool)) for name, tool in p.tools.items()]),
        ]:
            if items:
                lines.append(group + ":")
                for name, description in items:
                    lines.append(f"- {name}: {description}")
                    pulls.append("  " + shlex.join([*cmd, option, f"{p.name}/{name}"]))
    if pulls:
        lines.extend(["", "Pull one item (copy the command as printed):", *pulls])
    return "\n".join(lines) + "\n"


def _item(entries, name, where):
    if name not in entries:
        raise PackError(f"{where}: unknown {name}; available: {', '.join(entries) or 'none'}")
    return entries[name]


def _pinned(r, name):
    return _item({p.name: p for p in r.packs}, name, r.name)


def topic_text(resolution, pack, topic):
    p = _pinned(resolution, pack).pack
    t = _item({item.name: item for item in p.topics}, topic, f"{pack} topics")
    lines = ["# " + t.title]
    for e in t.entries:
        if isinstance(e, Heading):
            lines.append("#" * e.level + " " + e.text)
        elif isinstance(e, Question):
            lines.append("- ? " + e.text)
        else:
            mark = e.check + (", exercised" if e.exercised else "")
            lines.append(f"- {e.id} {e.text} [src: {e.refs_text}] ({mark})")
    return "\n".join(lines) + "\n"


def instruction_text(resolution, store, pack, kind, name, cache):
    p = _pinned(resolution, pack)
    entries = {"skill": p.pack.skills, "flow": p.pack.flows}[kind]
    _item(entries, name, f"{pack} {kind}s")
    root = export_pack(store, p, cache) / f"{kind}s" / name
    main = root / "SKILL.md"
    try:
        text = main.read_text(encoding="utf-8")
    except UnicodeError as error:
        raise PackError(f"{main}: {error}") from error
    files = [str(path) for path in sorted(root.rglob("*")) if path.is_file() and path != main]
    return "\n".join([text.rstrip("\n"), f"{kind} files (pinned): {root}", *files]) + "\n"


def callable_text(resolution, store, pack, kind, name, cache):
    pinned = _pinned(resolution, pack)
    p = pinned.pack
    entries = {"transform": p.transforms, "tool": p.tools}[kind]
    item = _item(entries, name, f"{pack} {kind}s")
    root = export_pack(store, pinned, cache)
    path = root / item.path
    usage = [str(path)]
    ports = []
    for role, group in (("input", item.inputs), ("output", item.outputs)):
        for key, port in group.items():
            port_type = p.types[port["type"]]
            if role == "input":
                presence = "optional" if port.get("optional") else "required"
                label = f"--{key} PATH ({presence})"
                if not port.get("optional"):
                    usage.extend([f"--{key}", "PATH"])
            else:
                label = f"DIR/{filename(key, port_type)}"
            schema = f"schema {root / port_type.schema}" if port_type.schema else "no schema"
            details = [f"{role} {label}: {port['type']} ({port_type.format}, {schema})", port_type.description]
            if "description" in port:
                details.append(port["description"])
            ports.append(" — ".join(details))
    for key, param in item.params.items():
        if "default" in param:
            presence = "default " + json.dumps(param["default"], ensure_ascii=False)
            value = argv_value(param["default"])
        else:
            presence = "required"
            value = "VALUE"
        usage.extend([f"--{key}", value])
        ports.append(f"parameter --{key} VALUE: {param['type']} ({presence}) — {param['description']}")
    usage.extend(["--out", "DIR"])
    lines = [f"{kind} {pack}/{name}: {item.description}", f"path: {path}",
             "usage: " + shlex.join(usage), "--out DIR must be an existing empty directory.", *ports,
             "needs: " + (", ".join(item.needs) or "none")]
    if recipe := item.declaration.get("environment_recipe"):
        lines.append(f"environment recipe: {root / recipe}")
    if item.wraps:
        lines.append("wraps:")
        lines.extend(_wrap_line(step, p.sources) for step in item.wraps)
    lines.append("evidence: " + (", ".join(item.evidence) or "none"))
    if kind == "tool":
        lines.append(f"reproducible: {json.dumps(item.reproducible)}")
        for effect in item.effects:
            condition = effect.get("when")
            qualifiers = [f"when {condition}" if condition else "every run"]
            if "by" in effect:
                qualifiers.append(f"by {effect['by']}")
            lines.append(f"effect: {effect['kind']} {effect['target']} ({'; '.join(qualifiers)})")
        if not item.effects:
            lines.append("effects: none")
        lines.append("repeat: " + (item.repeat or "unspecified"))
        lines.append(f"status: {_callable_status(p, name)}")
    else:
        lines.extend(["boundary: confined and reproducible", f"status: {_callable_status(p, name)}"])
    return "\n".join(lines) + "\n"
