"""Contract tests for typed files and the supported Table Schema profile."""
import json

import pytest

from lore.packs._errors import PackError
from lore.packs._reader import at_commit, working_tree
from lore.packs._types import filename, parse_types, validate_value
from .conftest import commit_all, init, put

PROFILE = "https://datapackage.org/profiles/2.0/tableschema.json"
BASE = "packs/widgets"
SCHEMA = "schemas/sheet.json"
DECLARATION = {"description": "A sheet of measurements", "format": "csv", "schema": SCHEMA}
FIELDS = [{"name": "group", "type": "string"}, {"name": "id", "type": "integer"}]


def schema_type(root, **properties):
    descriptor = {"$schema": PROFILE, "fields": FIELDS, **properties}
    put(root / BASE, SCHEMA, json.dumps(descriptor))
    return parse_types(working_tree(root), BASE, {"sheet": DECLARATION})["sheet"]


def check_value(root, pack_type, data):
    path = root / BASE / "value"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    validate_value(working_tree(root), f"{BASE}/value", pack_type)


@pytest.mark.parametrize("label,entry,problem", [
    ("Invalid", DECLARATION, "Invalid"),
    ("sheet", [], "sheet"),
    ("sheet", {"format": "csv"}, "description"),
    ("sheet", {"description": "A", "format": []}, "format"),
    ("sheet", {**DECLARATION, "other": 1}, "other"),
    ("sheet", {**DECLARATION, "format": "text"}, "schema"),
    ("sheet", {**DECLARATION, "schema": "schemas/../outside"}, "schemas/"),
    ("sheet", {**DECLARATION, "schema": "elsewhere/a.json"}, "schemas/"),
    ("sheet", DECLARATION, "sheet.json"),
])
def test_invalid_declaration(tmp_path, label, entry, problem):
    with pytest.raises(PackError, match=problem):
        parse_types(working_tree(tmp_path), BASE, {label: entry})


@pytest.mark.parametrize("properties,problem", [
    ({"$schema": ""}, "schema"),
    ({"foreignKeys": []}, "foreignKeys"),
    ({"fields": []}, "fields"),
    ({"fields": [FIELDS[0], FIELDS[0]]}, "group"),
    ({"fields": [{"name": "value"}]}, "type"),
    ({"fields": [{"name": "", "type": "string"}]}, "name"),
    ({"fields": [{**FIELDS[0], "description": 7}]}, "description"),
    ({"fields": [{**FIELDS[0], "format": "uri"}]}, "format"),
    ({"fieldsMatch": "partial"}, "fieldsMatch"),
    ({"primaryKey": ["absent"]}, "primaryKey"),
    ({"primaryKey": []}, "primaryKey"),
    ({"missingValues": ["NA", 7]}, "missingValues"),
    ({"missingValues": ["NA", "NA"]}, "missingValues"),
])
def test_invalid_schema_without_a_case(tmp_path, properties, problem):
    with pytest.raises(PackError, match=problem):
        schema_type(tmp_path, **properties)


@pytest.mark.parametrize("field_type,constraints,problem", [
    ("string", {"minimum": 0}, "minimum"),
    ("integer", {"maximum": 1.5}, "maximum"),
    ("number", {"maximum": "NaN"}, "NaN is not an ordered bound"),
    ("integer", {"minimum": True}, "minimum"),
    ("number", {"enum": [1, {}]}, "enum"),
    ("string", {"unique": 1}, "unique"),
    ("string", {"required": "true"}, "required"),
    ("string", {"pattern": ".*"}, "pattern"),
])
def test_invalid_field_constraint_without_a_case(tmp_path, field_type, constraints, problem):
    with pytest.raises(PackError, match=problem):
        schema_type(tmp_path, fields=[{"name": "value", "type": field_type, "constraints": constraints}])


def test_pinned_schema_and_value_use_the_same_revision(tmp_path):
    root = init(tmp_path / "store")
    schema_type(root, fieldsMatch="subset", primaryKey=["group", "id"])
    put(root / BASE, "values.csv", '\ufeffid,note,group\r\n01,"two,""parts""",x\r\n2,"many\nlines",x')
    pinned = at_commit(root, commit_all(root, "schema and case"))
    put(root / BASE, SCHEMA, "broken")
    put(root / BASE, "values.csv", "broken")
    pack_type = parse_types(pinned, BASE, {"sheet": DECLARATION})["sheet"]
    assert pack_type.schema == SCHEMA
    validate_value(pinned, f"{BASE}/values.csv", pack_type)


@pytest.mark.parametrize("descriptor,data,problem", [
    ({}, b"id,group\n1,a", "header"),
    ({"fieldsMatch": "subset"}, b"id,other\n1,a", "header"),
    ({"primaryKey": "id"}, b"group,id\na,1\nb,01", "primaryKey"),
    ({"primaryKey": ["group", "id"]}, b"group,id\na,1\na,+01", "primaryKey"),
    ({"primaryKey": ["group", "id"], "missingValues": ["-"]}, b"group,id\na,-", "primaryKey"),
])
def test_headers_and_primary_keys(tmp_path, descriptor, data, problem):
    sheet = schema_type(tmp_path, **descriptor)
    with pytest.raises(PackError, match=problem):
        check_value(tmp_path, sheet, data)


@pytest.mark.parametrize("kind,constraints,rows,problem", [
    ("integer", {}, "2.0", "integer"),
    ("number", {}, "2_5", "number"),
    ("integer", {"required": True}, "-", "required"),
    ("integer", {"unique": True}, "1\n+01", "unique"),
    ("string", {"enum": ["case", "control"]}, "bad", "enum"),
    ("number", {"minimum": 1.5}, "1.499", "minimum"),
    ("number", {"maximum": 1.5}, "1.50000000000000000001", "maximum"),
])
def test_violated_field_constraints(tmp_path, kind, constraints, rows, problem):
    sheet = schema_type(tmp_path, fields=[{"name": "value", "type": kind, "constraints": constraints}],
                        missingValues=["-"])
    with pytest.raises(PackError, match=problem):
        check_value(tmp_path, sheet, ("value\n" + rows).encode())


def test_typed_constraints_ignore_optional_missing_values_and_include_bounds(tmp_path):
    sheet = schema_type(tmp_path, fields=[{"name": "value", "type": "number", "constraints": {
        "enum": [1.2, 11], "minimum": 1.2, "maximum": 11, "unique": True}}], missingValues=["-"])
    check_value(tmp_path, sheet, b"value\n1.20\n-\n+1.1E1\n-")


@pytest.mark.parametrize("format_name,suffix,valid,invalid", [
    ("text", ".txt", b"notes", b"\xff"),
    ("json", ".json", b'{"good": 1}', b'{"bad": NaN}'),
    ("file", "", b"\xff", None),
    ("csv", ".csv", b'item,count\nx,2\n', b'item,count\nx'),
    ("tsv", ".tsv", b'item\tcount\n"x\ty"\t2', b'item\tcount\nx\ty\t2'),
])
def test_described_files(tmp_path, format_name, suffix, valid, invalid):
    pack_type = parse_types(working_tree(tmp_path), BASE, {"value": {
        "description": "Output value", "format": format_name}})["value"]
    assert filename("result", pack_type) == "result" + suffix
    check_value(tmp_path, pack_type, valid)
    if invalid is not None:
        with pytest.raises(PackError, match="value"):
            check_value(tmp_path, pack_type, invalid)


@pytest.mark.parametrize("data", [b"", b"one,\n", b"one,one\n", b'one\nun"quoted', b'one\n"open',
                                   b'one\n"closed"tail', b"one\n\xff"])
def test_csv_rejects_invalid_header_or_quoting(tmp_path, data):
    value_type = parse_types(working_tree(tmp_path), BASE, {"x": {"description": "Table", "format": "csv"}})["x"]
    with pytest.raises(PackError, match="value"):
        check_value(tmp_path, value_type, data)


def test_directory_values_check_the_whole_tree(tmp_path):
    reader = working_tree(tmp_path)
    directory = parse_types(reader, BASE, {"x": {"description": "Tree", "format": "directory"}})["x"]
    assert filename("output", directory) == "output"
    put(tmp_path / BASE, "value/sub/file", "ok")
    validate_value(reader, f"{BASE}/value", directory)
    (tmp_path / BASE / "value/sub/bad").symlink_to("file")
    with pytest.raises(PackError, match="bad"):
        validate_value(reader, f"{BASE}/value", directory)
    with pytest.raises(PackError, match="directory"):
        validate_value(reader, f"{BASE}/value/sub/file", directory)


@pytest.mark.parametrize("choices", [[], [1, 1.0], [1, "2"]])
def test_enum_requires_nonempty_distinct_values_of_one_representation(tmp_path, choices):
    field = {"name": "size", "type": "number", "constraints": {"enum": choices}}
    with pytest.raises(PackError, match="enum"):
        schema_type(tmp_path, fields=[field])


def test_numeric_constraint_strings_are_cast_before_comparison(tmp_path):
    field = {"name": "size", "type": "number", "constraints": {
        "minimum": "-0.5", "maximum": "2", "enum": ["-0.50", "2.0"]}}
    sheet = schema_type(tmp_path, fields=[field])
    check_value(tmp_path, sheet, b"size\n-.5\n+2")
    with pytest.raises(PackError, match="enum"):
        check_value(tmp_path, sheet, b"size\n1")
