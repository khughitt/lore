"""Pack-local file types and validation of their Table Schema descriptors and values."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import json
import re

from . import _format
from ._errors import PackError
from ._reader import relative


_PROFILE = "https://datapackage.org/profiles/2.0/tableschema.json"
_EXTENSIONS = {"csv": ".csv", "tsv": ".tsv", "json": ".json", "text": ".txt", "file": "", "directory": ""}
_INTEGER = re.compile(r"[+-]?[0-9]+")
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?|NaN|-?INF", re.I)


@dataclass(frozen=True)
class _TableSchema:
    fields: dict
    match: str
    missing: frozenset[str]
    primary_key: tuple[str, ...]


@dataclass(frozen=True)
class PackType:
    description: str
    format: str
    schema: str | None = None
    _table: _TableSchema | None = None


def filename(name, pack_type):
    return name + _EXTENSIONS[pack_type.format]


def _object(value, keys, where):
    if not isinstance(value, dict):
        raise PackError(f"{where}: expected a table or object")
    unknown = value.keys() - keys
    if unknown:
        raise PackError(f"{where}: unknown key {min(unknown)}")


def _json(text, where, *, descriptor=False):
    def reject_constant(token):
        raise ValueError(f"invalid JSON constant {token}")

    def unique_properties(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("duplicate schema property")
        return obj

    try:
        return json.loads(text, parse_constant=reject_constant, parse_float=Decimal, parse_int=Decimal,
                          object_pairs_hook=unique_properties if descriptor else None)
    except (ValueError, UnicodeError, InvalidOperation, RecursionError) as error:
        raise PackError(f"{where}: invalid JSON: {error}") from error


def _constraint_value(value, kind, where):
    if isinstance(value, str):
        return _logical(value, kind, where)
    if isinstance(value, Decimal) and kind != "string":
        if kind == "number" or value == value.to_integral_value():
            return value
    raise PackError(f"{where}: expected a {kind} constraint value")


def _field(field, where):
    _object(field, {"name", "type", "description", "constraints"}, where)
    if not _format.string(field.get("name")):
        raise PackError(f"{where}: invalid field name")
    where = f"{where} ({field['name']})"
    kind = field.get("type")
    if kind not in ("integer", "number", "string"):
        raise PackError(f"{where}: unsupported field type {kind!r}")
    if "description" in field and not isinstance(field["description"], str):
        raise PackError(f"{where}: expected a description string")
    constraints = field.get("constraints", {})
    _object(constraints, {"required", "unique", "enum", "minimum", "maximum"}, f"{where}.constraints")
    for key, value in constraints.items():
        at = f"{where}.constraints.{key}"
        if key in ("required", "unique"):
            if not isinstance(value, bool):
                raise PackError(f"{at}: expected a boolean")
        elif key == "enum":
            if (not isinstance(value, list) or not value
                    or not all(type(v) is type(value[0]) for v in value)):
                raise PackError(f"{at}: expected a nonempty array of one type")
            allowed = frozenset(_constraint_value(v, kind, at) for v in value)
            if len(allowed) != len(value):
                raise PackError(f"{at}: duplicate value")
            constraints[key] = allowed
        else:
            if kind == "string":
                raise PackError(f"{at}: expected a numeric field")
            bound = _constraint_value(value, kind, at)
            if bound == "NaN":
                raise PackError(f"{at}: NaN is not an ordered bound")
            constraints[key] = bound


def _missing_values(values, where):
    if not isinstance(values, list):
        raise PackError(f"{where}: missingValues must be an array")
    if all(isinstance(item, dict) for item in values):
        labels = set()
        for item in values:
            _object(item, {"value", "label"}, f"{where}.missingValues")
            if "label" in item:
                label = item["label"]
                if not isinstance(label, str) or label in labels:
                    raise PackError(f"{where}: invalid or repeated missingValues label")
                labels.add(label)
        values = [item.get("value") for item in values]
    if not all(isinstance(item, str) for item in values) or len(set(values)) != len(values):
        raise PackError(f"{where}: missingValues must name distinct strings")
    return frozenset(values)


def _schema(reader, path):
    descriptor = _json(reader.read(path), path, descriptor=True)
    _object(descriptor, {"$schema", "fields", "fieldsMatch", "primaryKey", "missingValues"}, path)
    if descriptor.get("$schema") != _PROFILE:
        raise PackError(f"{path}: expected $schema {_PROFILE}")
    match = descriptor.get("fieldsMatch", "exact")
    if match not in ("exact", "subset"):
        raise PackError(f"{path}: unsupported fieldsMatch {match!r}")
    entries = descriptor.get("fields")
    if not isinstance(entries, list) or not entries:
        raise PackError(f"{path}: expected nonempty fields array")
    fields = {}
    for i, field in enumerate(entries):
        _field(field, f"{path}.fields[{i}]")
        name = field["name"]
        if name in fields:
            raise PackError(f"{path}: duplicate field {name!r}")
        fields[name] = field
    primary_key = descriptor.get("primaryKey", [])
    if "primaryKey" in descriptor:
        if isinstance(primary_key, str):
            primary_key = [primary_key]
        if (not isinstance(primary_key, list) or not primary_key
                or not all(isinstance(k, str) and k in fields for k in primary_key)
                or len(set(primary_key)) != len(primary_key)):
            raise PackError(f"{path}: primaryKey must name distinct declared fields")
    return _TableSchema(fields, match, _missing_values(descriptor.get("missingValues", [""]), path),
                        tuple(primary_key))


def parse_types(reader, base, declarations):
    where = f"{base}/PACK.toml: types"
    if not isinstance(declarations, dict):
        raise PackError(f"{where}: expected a table")
    types = {}
    for name, entry in declarations.items():
        at = f"{where}.{name}"
        if not _format.name(name):
            raise PackError(f"{at}: invalid type name")
        _object(entry, {"description", "format", "schema"}, at)
        if not _format.string(entry.get("description")):
            raise PackError(f"{at}: expected a description")
        fmt = entry.get("format")
        if not isinstance(fmt, str) or fmt not in _EXTENSIONS:
            raise PackError(f"{at}: unsupported format {fmt!r}")
        path = entry.get("schema")
        table = None
        if "schema" in entry:
            if fmt not in ("csv", "tsv"):
                raise PackError(f"{at}: schema applies only to csv or tsv")
            if not isinstance(path, str) or not relative(path) or not path.startswith("schemas/"):
                raise PackError(f"{at}: expected a schema file under schemas/")
            table = _schema(reader, f"{base}/{path}")
        types[name] = PackType(entry["description"], fmt, path, table)
    return types


def _rows(text, delimiter, path):
    # csv.reader(strict=True) still accepts stray quotes in unquoted fields.
    # Match one complete field and separator at a time, including embedded newlines.
    token = re.compile(rf'("(?:""|[^"]++)*+"|[^{delimiter}"\r\n]*+)({delimiter}|\r\n?|\n|\Z)')
    if not text:
        return
    row = []
    pos = 0
    while True:
        match = token.match(text, pos)
        if match is None:
            raise PackError(f"{path}: invalid quoting at character {pos + 1}")
        value, following = match.groups()
        row.append(value[1:-1].replace('""', '"') if value.startswith('"') else value)
        pos = match.end()
        if following != delimiter:
            yield row
            if pos == len(text):
                return
            row = []


def _logical(raw, kind, where):
    if kind == "string":
        return raw
    pattern = _INTEGER if kind == "integer" else _NUMBER
    if not pattern.fullmatch(raw):
        raise PackError(f"{where}: expected {kind}, got {raw!r}")
    # A canonical key lets uniqueness checks recognize another spelling of NaN.
    if raw.lower() == "nan":
        return "NaN"
    try:
        return Decimal(raw)
    except InvalidOperation as error:
        raise PackError(f"{where}: unrepresentable {kind} {raw!r}") from error


def _check_cell(raw, field, missing, seen, where):
    constraints = field.get("constraints", {})
    if raw in missing:
        if constraints.get("required"):
            raise PackError(f"{where}: required value is missing")
        return None
    value = _logical(raw, field["type"], where)
    if "enum" in constraints and value not in constraints["enum"]:
        raise PackError(f"{where}: value outside enum")
    if "minimum" in constraints and (value == "NaN" or value < constraints["minimum"]):
        raise PackError(f"{where}: value fails minimum")
    if "maximum" in constraints and (value == "NaN" or value > constraints["maximum"]):
        raise PackError(f"{where}: value fails maximum")
    if constraints.get("unique"):
        if value in seen:
            raise PackError(f"{where}: value must be unique")
        seen.add(value)
    return value


def _check_table(text, delimiter, schema, path):
    rows = _rows(text, delimiter, path)
    header = next(rows, [])
    if not header or not all(_format.string(label) for label in header) or len(set(header)) != len(header):
        raise PackError(f"{path}: expected a header with distinct nonempty fields")
    if schema:
        positions = {name: index for index, name in enumerate(header)}
        if schema.fields.keys() - positions.keys() or (schema.match == "exact" and list(schema.fields) != header):
            raise PackError(f"{path}: header does not match schema fields ({schema.match})")
        columns = [(positions[name], field, set()) for name, field in schema.fields.items()]
        primary_keys = set()
    for number, row in enumerate(rows, 2):
        where = f"{path}: row {number}"
        if len(row) != len(header):
            raise PackError(f"{where}: expected {len(header)} columns, got {len(row)}")
        if schema:
            values = {field["name"]: _check_cell(row[index], field, schema.missing, seen,
                                                 f"{where}, {field['name']}")
                      for index, field, seen in columns}
            if schema.primary_key:
                key = tuple(values[name] for name in schema.primary_key)
                if None in key or key in primary_keys:
                    raise PackError(f"{where}: missing or duplicate primaryKey {key}")
                primary_keys.add(key)


def validate_value(reader, path, pack_type):
    if pack_type.format == "directory":
        if reader.kind(path) != "directory":
            raise PackError(f"{path}: expected a directory")
        reader.list(path)  # Refuse unsupported entries anywhere below the directory.
        return
    if pack_type.format == "file":
        if reader.kind(path) != "file":
            raise PackError(f"{path}: expected a regular file")
        return
    data = reader.read(path)
    table = pack_type.format in ("csv", "tsv")
    try:
        text = data.decode("utf-8-sig" if table else "utf-8")
    except UnicodeError as error:
        raise PackError(f"{path}: expected UTF-8: {error}") from error
    if table:
        _check_table(text, "," if pack_type.format == "csv" else "\t", pack_type._table, path)
    elif pack_type.format == "json":
        _json(text, path)
