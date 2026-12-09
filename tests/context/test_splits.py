"""Split boundaries preserve the surrounding review, test and wait rules."""
from lore.context._applicability import parse
from lore.context._corpus import load

from .conftest import ROOT

REVIEW_FALLBACK = b'  When the reviewer could not run the command'
OFF = b'- When the effective policy disables routine broad runs'
BROAD = b'- Under effective broad policy, while changing code'
REVIEW_TAIL = b'  `n` counts from 1'
TESTS_COMMON = b'- The protected focused route'


def starting(corpus, prefix):
    matches = [r for r in corpus.rules if corpus.artifact[r.offset:r.offset + r.length].startswith(prefix)]
    assert len(matches) == 1, prefix
    return matches[0]


def test_split_ranges_are_adjacent_and_only_the_branches_have_entries():
    corpus = load(ROOT, 'working')
    entries = parse(corpus.applicability)
    review = [starting(corpus, prefix) for prefix in (b'- Each review of a spec', REVIEW_FALLBACK, REVIEW_TAIL)]
    tests = [starting(corpus, prefix) for prefix in (b'- Test execution policy', OFF, TESTS_COMMON, BROAD)]
    for group in (review, tests):
        assert all(a.offset + a.length == b.offset for a, b in zip(group, group[1:]))
    assert review[1].id not in entries
    assert review[-1].id not in entries
    assert tests[2].id not in entries


def test_wait_rule_keeps_the_bytes_hq_renders():
    corpus = load(ROOT, 'working')
    wait = next(r for r in corpus.rules if r.id == 'rule:369c00284c7e47028337d6e8c06e41e7')
    assert wait.sha256 == '6191033db0292e977b386d3ac2e5b7a444e2a1736cda6a393c2995634ea1d58a'
