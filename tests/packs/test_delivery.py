from lore.packs._delivery import load_text, topic_text
from lore.packs._recipe import resolve_shared
from .conftest import make_store


def test_index_and_topic(tmp_path):
    store = make_store(tmp_path / "store")
    r = resolve_shared(store, "widgets", "HEAD")
    index = load_text(r)
    assert ("- measuring: Measuring widgets (2 statements: 1 sourced, 1 reviewed, 1 exercised; "
            "by source kind: analysis 1, publication 1, software 1; 1 open questions)") in index
    assert "## Local layer" not in index and "\nlocal:" not in index
    text = topic_text(r, "widgets", "measuring")
    assert text.index("## Measurements") < text.index("wid-meas-001") < text.index("wid-meas-002") < text.index("- ?")
    assert "digest:" not in text and "by:" not in text

