import hashlib
import json

import pytest

from lore.packs._errors import PackError
from lore.packs._statements import Heading, Question, Ref, parse_topic, statement_digest
from lore.packs._sources import parse_sources


def topic(body):
    return parse_topic("measuring", ("# Measuring widgets\n" + body).encode(), "k.md")


TEXT = "- `wid-1` Check `w[i]` at {a, b},\n  using a gauge. [src: manual ch.2] {check: sourced}"
SOURCES = parse_sources(b'[manual]\nkind="publication"\ntitle="Gauge"\ndoi="1"', "s.toml")


def test_document_order_text_and_digest():
    parsed = topic("## Checks\n" + TEXT + "\n- ? Which gauge?")
    s = parsed.statements[0]
    assert parsed.entries == (Heading(2, "Checks"), s, Question("Which gauge?"))
    assert s.refs == (Ref("manual", "ch.2"),)
    entry = json.dumps(dict(id="manual", title="Gauge", kind="publication", fields={"doi": "1"}),
                       sort_keys=True, separators=(",", ":"))
    payload = f"Check `w[i]` at {{a, b}}, using a gauge.\nmanual ch.2\n{entry}"
    assert statement_digest(s, SOURCES) == hashlib.sha256(payload.encode()).hexdigest()
    for body in [TEXT.replace("\n  ", " "), TEXT.replace("\n", "\r\n")]:
        assert statement_digest(topic(body).statements[0], SOURCES) == statement_digest(s, SOURCES)


@pytest.mark.parametrize("body", ["advice", "- advice", TEXT + "\n  - nested", TEXT + "\n" + TEXT,
                                  TEXT.replace("sourced", "reviewed"),
                                  TEXT.replace("sourced", "reviewed; by: agent; date: 2026-01-01; digest: " + "0"*64)])
def test_invalid_line(body):
    with pytest.raises(PackError, match=r"k\.md:\d+"):
        topic(body)


@pytest.mark.parametrize("data", [b"## No title", b"\xff"])
def test_invalid_document(data):
    with pytest.raises(PackError, match="k.md"):
        parse_topic("m", data, "k.md")


@pytest.mark.parametrize("mark", ["sourced", "reviewed; by: person:alex; date: 2026-01-01; digest: " + "1"*64])
def test_exercised_independent_of_check(mark):
    assert topic(TEXT.replace("sourced", mark + "; exercised: run")).statements[0].exercised == ("run",)



def test_ref_block_whitespace_is_normalized():
    original = topic(TEXT).statements[0]
    spaced = topic(TEXT.replace("manual ch.2]", "manual ch.2   ]")).statements[0]
    assert statement_digest(spaced, SOURCES) == statement_digest(original, SOURCES)
