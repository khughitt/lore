import pytest

from lore.packs._errors import PackError
from lore.packs._sources import parse_sources


@pytest.mark.parametrize("identifier", ["doi", "pmid", "isbn", "preprint"])
def test_publication_identifier(identifier):
    raw = f'[paper]\nkind="publication"\ntitle="Widgets"\n{identifier}="one"'
    assert parse_sources(raw.encode(), "sources.toml")["paper"].fields == {identifier: "one"}


@pytest.mark.parametrize("kind,missing", [
    ("publication", "doi"), ("web", "read"), ("software", "version"),
    ("document", "locator"), ("analysis", "summary"), ("statement", "who"),
])
def test_requires_kind_specific_fields(kind, missing):
    with pytest.raises(PackError, match=missing):
        parse_sources(f'[source]\nkind="{kind}"\ntitle="Title"'.encode(), "sources.toml")


def test_lists_all_problems():
    with pytest.raises(PackError) as caught:
        parse_sources(b'[Bad]\nkind="other"\ntitle=""\n[second]\nkind="web"', "s.toml")
    for term in ["Bad", "kind", "title", "second", "url", "read"]:
        assert term in str(caught.value)

