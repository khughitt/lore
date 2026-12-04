"""Parse the restricted topic Markdown and bind reviews to cited evidence."""
from dataclasses import asdict, dataclass
import hashlib
import json
import re

from . import _format
from ._errors import PackError
from ._sources import Source


@dataclass(frozen=True)
class Ref:
    source: str
    locator: str


@dataclass(frozen=True)
class Statement:
    id: str
    text: str
    refs: tuple[Ref, ...]
    refs_text: str
    check: str
    by: str | None
    date: str | None
    digest: str | None
    exercised: tuple[str, ...]
    line: int


@dataclass(frozen=True)
class Heading:
    level: int
    text: str


@dataclass(frozen=True)
class Question:
    text: str


@dataclass(frozen=True)
class Topic:
    name: str
    title: str
    entries: tuple[Heading | Statement | Question, ...]

    @property
    def statements(self):
        return tuple(entry for entry in self.entries if isinstance(entry, Statement))

    @property
    def questions(self):
        return tuple(entry.text for entry in self.entries if isinstance(entry, Question))


def _statement(item, line):
    match = re.fullmatch(r"- `([a-z][a-z0-9-]*)` (.+) \[src: ([^\]]+)\] \{([^{}]+)\}", item)
    if not match:
        raise PackError("expected statement id, text, [src: ...] and {check: ...}")
    ident, text, refs_text, mark_text = match.groups()
    refs_text = refs_text.strip()
    refs = []
    for part in refs_text.split(";"):
        source, _, locator = part.strip().partition(" ")
        if not _format.name(source):
            raise PackError(f"invalid source reference {part!r}")
        refs.append(Ref(source, locator))
    marks = {}
    for part in mark_text.split(";"):
        key, sep, value = part.strip().partition(":")
        if not sep or not value.strip() or key in marks or key not in ("check", "by", "date", "digest", "exercised"):
            raise PackError(f"invalid or duplicate mark {part!r}")
        marks[key] = value.strip()
    check = marks.get("check")
    if check not in ("reviewed", "sourced"):
        raise PackError("check must be reviewed or sourced")
    by, date, digest = (marks.get(key) for key in ("by", "date", "digest"))
    if check == "reviewed":
        missing = [k for k in ("by", "date", "digest") if k not in marks]
        if missing:
            raise PackError("reviewed requires " + ", ".join(missing))
        if not re.fullmatch(r"person:\S.*|[^\s/:]+/[^\s/]+", by):
            raise PackError("by must name person:<name> or harness/model")
        if not _format.date(date) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise PackError("invalid review date or digest")
    elif by or date or digest:
        raise PackError("review metadata requires check: reviewed")
    exercised = tuple(s.strip() for s in marks["exercised"].split(",")) if "exercised" in marks else ()
    if not all(map(_format.name, exercised)):
        raise PackError("invalid exercised source id")
    return Statement(ident, text, tuple(refs), refs_text, check, by, date, digest, exercised, line)


def parse_topic(name: str, data: bytes, where: str) -> Topic:
    try:
        lines = data.decode().splitlines()
    except UnicodeError as error:
        raise PackError(f"{where}: {error}") from error
    entries, errors, ids = [], [], set()
    title = None
    index = 0
    while index < len(lines):
        raw = lines[index].rstrip()
        index += 1
        line = index
        if not raw:
            continue
        if title is None:
            if not raw.startswith("# ") or not raw[2:].strip():
                errors.append(f"{where}:{line}: expected a # title")
            title = raw[2:].strip()
            continue
        if heading := re.fullmatch(r"(#{2,6})\s+(\S.*)", raw):
            entries.append(Heading(len(heading[1]), heading[2]))
            continue
        if raw.startswith("- "):
            parts = [raw]
            while index < len(lines) and re.match(r"^\s+\S", lines[index]):
                cont = lines[index].strip()
                if re.match(r"(?:[-*+#]|\d+[.)])\s", cont):
                    break
                parts.append(cont)
                index += 1
            item = " ".join(" ".join(parts).split())
            if item.startswith("- ? "):
                entries.append(Question(item[4:]))
                continue
            try:
                s = _statement(item, line)
                if s.id in ids:
                    raise PackError(f"duplicate statement {s.id}")
                ids.add(s.id)
                entries.append(s)
            except PackError as error:
                errors.append(f"{where}:{line}: {error}")
        else:
            errors.append(f"{where}:{line}: expected a heading, statement or question")
    if title is None:
        errors.append(f"{where}:1: missing topic title")
    if errors:
        raise PackError("\n".join(errors))
    return Topic(name, title, tuple(entries))


def statement_digest(statement: Statement, sources: dict[str, Source]) -> str:
    payload = [statement.text, statement.refs_text]
    for key in sorted({r.source for r in statement.refs}):
        if key not in sources:
            raise PackError(f"{statement.id}: unknown source {key}")
        payload.append(json.dumps(asdict(sources[key]), sort_keys=True, separators=(",", ":"), ensure_ascii=False))
    return hashlib.sha256("\n".join(payload).encode()).hexdigest()

