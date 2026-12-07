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


def test_existing_entries_keep_band_delivery_after_claude_approval():
    candidates = [
        ('48ef50fb32d24e7fa13b92a69affc29b', 'target.test_policy', 'in', 'broad', 'off'),
        ('da431a1b3ac14c21800cb5488031d7e8', 'target.test_front_door', 'eq', True, False),
        ('6d4b70ba6bee49de980520cbdeab198e', 'host.host_budget', 'eq', True, False),
        ('5b1c2e9a734c498fb8285b1eb1cba9cf', 'actor.shell', 'in', 'zsh', 'bash'),
        ('0472de81465f41dcb870eec7f86bfa47', 'actor.skills', 'in', 'shell', 'native'),
    ]
    corpus = load(ROOT, 'working')
    hashes = {rule.id: rule.sha256 for rule in corpus.rules}
    entries = parse(corpus.applicability)
    ids = ['rule:' + rule for rule, *_ in candidates]
    reviewed = parse(with_reviewed(corpus.applicability.decode(), entries, hashes, ids).encode())
    for (rule, name, op, yes, no), rule_id in zip(candidates, ids, strict=True):
        assertion = FactTest(name, op, (yes,) if op == 'in' else yes)
        assert entries[rule_id].alternatives == (Alternative((assertion,), ()), OTHER_HARNESSES)
        rule = next(r for r in corpus.rules if r.id == rule_id)
        for harness, value in itertools.product(('pi', None, 'claude-code'), (yes, no, None)):
            facts = {key: {'value': val, 'source': 'fixture'} for key, val in
                     [('actor.harness', harness), (name, value)] if val is not None}
            context = load_context({'schema': 1, 'name': 'fixture', 'facts': facts})
            selected, = decide([rule], reviewed, context, shadow=False)
            assert selected.include == (harness != 'claude-code' or value != no)
