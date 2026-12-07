"""Claude-specific approvals preserve live selection for other harnesses."""
import itertools

from lore.context._applicability import Alternative, Test as FactTest, parse, with_reviewed
from lore.context._corpus import load
from lore.context._facts import load_context
from lore.context._selection import decide

from .conftest import ROOT
from .test_splits import BROAD, IDENTITY, OFF, starting

OTHER_HARNESSES = Alternative((FactTest('actor.harness', 'not_in', ('claude-code',)),), ())


def test_split_entries_scope_omission_to_claude():
    corpus = load(ROOT, 'working')
    rules = [starting(corpus, prefix) for prefix in (IDENTITY, OFF, BROAD)]
    entries = parse(corpus.applicability)
    assert entries[rules[0].id].alternatives == (OTHER_HARNESSES,)
    for rule, policy in zip(rules[1:], ('off', 'broad'), strict=True):
        assert entries[rule.id].alternatives == (
            Alternative((FactTest('target.test_policy', 'in', (policy,)),), ()), OTHER_HARNESSES,
        )

    hashes = {rule.id: rule.sha256 for rule in corpus.rules}
    reviewed = parse(with_reviewed(corpus.applicability.decode(), entries, hashes,
                                    [rule.id for rule in rules]).encode())
    for harness, policy in itertools.product(('pi', None, 'claude-code'), ('off', 'broad', None)):
        facts = {key: {'value': value, 'source': 'fixture'} for key, value in
                 [('actor.harness', harness), ('target.test_policy', policy)] if value is not None}
        context = load_context({'schema': 1, 'name': 'fixture', 'facts': facts})
        omitted = {d.rule for d in decide(rules, reviewed, context, shadow=False) if not d.include}
        expected = set()
        if harness == 'claude-code':
            expected.add(rules[0].id)
            if policy is not None:
                expected.add(rules[1 if policy == 'broad' else 2].id)
        assert omitted == expected, (harness, policy)
