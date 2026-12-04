"""Source entries and their kind-specific evidence locators."""
from dataclasses import dataclass
from datetime import date as Date

from . import _format
from ._errors import PackError

REQUIRED = {
    "publication": (), "web": ("url", "read"), "software": ("package", "version", "document"),
    "document": ("origin", "version", "locator"), "analysis": ("project", "date", "summary", "locator"),
    "statement": ("who", "date"),
}
IDENTIFIERS = ("doi", "pmid", "isbn", "preprint")


@dataclass(frozen=True)
class Source:
    id: str
    kind: str
    title: str
    fields: dict[str, str]


def parse_sources(data: bytes, where: str) -> dict[str, Source]:
    sources = {}
    errors = []
    for key, row in _format.toml(data, where).items():
        prefix = f"{where}: {key}: "
        if not _format.name(key):
            errors.append(prefix + "invalid source id")
        if not isinstance(row, dict):
            errors.append(prefix + "expected a table")
            continue
        kind, title = row.get("kind"), row.get("title")
        if not _format.string(title):
            errors.append(prefix + "title must be a nonempty string")
        if not isinstance(kind, str) or kind not in REQUIRED:
            errors.append(prefix + "unknown or missing source kind")
            continue
        fields = {k: v.isoformat() if type(v) is Date else v for k, v in row.items()
                  if k not in ("kind", "title")}
        for field in sorted(set(fields) | set(REQUIRED[kind])):
            if not _format.string(fields.get(field)):
                errors.append(prefix + field + " must be a nonempty string")
            elif field in ("date", "read") and not _format.date(fields[field]):
                errors.append(prefix + field + " must be YYYY-MM-DD")
        if kind == "publication" and not any(_format.string(fields.get(k)) for k in IDENTIFIERS):
            errors.append(prefix + "expected doi, pmid, isbn or preprint")
        sources[key] = Source(key, kind, title, fields)
    if errors:
        raise PackError("\n".join(errors))
    return sources

