"""Checkout delivery keeps the manifest partition and fails visibly on drift."""
from dataclasses import replace
import json

import pytest

from lore.context import check
from lore.context._applicability import parse, with_reviewed
from lore.context._serving import Degraded, Served, Unusable, Verified, block, units, verify, worst_cases
from lore.context._homes import render_home, write_homes

from .conftest import A, AH, BH, build, corpus_of, write_tree
from .test_homes import CONTEXT, RAW, example

POINTER = ("Before you review, brief, dispatch, test, build or change in another checkout, "
           "run the checkout-rules lookup named in your instructions' Checkout rules line.")
LABEL = 'fixture'


def fixture_served(*, approve=False):
    corpus = corpus_of(*example())
    entries = parse(corpus.applicability)
    if approve:
        hashes = {r.id: r.sha256 for r in corpus.rules}
        text = with_reviewed(corpus.applicability.decode(), entries, hashes, [A])
        corpus = replace(corpus, applicability=text.encode())
        entries = parse(corpus.applicability)
    output = render_home(corpus, entries, RAW)
    return Served(output.generation, json.loads(output.manifest), corpus, RAW)


def policy(value):
    return {'target.test_policy': {'value': value, 'source': 'fixture'}}


@pytest.mark.parametrize(('approve', 'facts', 'kept'), [
    (False, policy('broad'), True), (True, policy('broad'), False),
    (True, policy('off'), True), (True, {}, True),
])
def test_only_reviewed_false_routes_are_omitted(approve, facts, kept):
    served = fixture_served(approve=approve)
    assert isinstance(verify(served), Verified)
    text = block(served, facts, LABEL)
    expected = f'Checkout rules for fixture (lore generation {served.generation}):\n'
    if kept:
        expected += '- A moved to the hook\n'
    assert text == expected + POINTER + '\n'


@pytest.mark.parametrize('field', ['applicability', 'home_context', 'artifact', 'manifest', 'rule'])
def test_hash_check_distinguishes_degraded_delivery_and_recovery(field):
    served = fixture_served(approve=True)
    corpus = served.corpus
    if field in ('artifact', 'manifest', 'applicability'):
        served = replace(served, corpus=replace(corpus, **{field: getattr(corpus, field) + b'\n'}))
    elif field == 'home_context':
        served = replace(served, home_context=RAW + b'\n')
    else:
        routes = tuple(replace(r, sha256='0' * 64) if r.id == A else r for r in corpus.rules)
        served = replace(served, corpus=replace(corpus, rules=routes))

    outcome = verify(served)
    text = block(served, policy('broad'), LABEL, root='/fixture/lore')
    if field in ('applicability', 'home_context'):
        assert isinstance(outcome, Degraded)
        assert 'Checkout rules degraded' in text
        assert '- A moved to the hook\n' in text
        assert '- C stays here' not in text
    else:
        assert isinstance(outcome, Unusable)
        assert '`/fixture/lore/instructions/AGENTS.md`' in text
        assert '- A moved to the hook' not in text


def test_long_paths_do_not_inflate_the_block_and_failure_details_are_bounded():
    served = fixture_served(approve=True)
    assert units(block(served, {}, 'an unregistered checkout')) < 9000
    bad_facts = {"x" * 500: {"value": "x", "source": "fixture"}}
    text = block(served, bad_facts, LABEL)
    detail = next(line for line in text.splitlines() if line.startswith('Checkout rules degraded'))
    assert units(detail.partition(' — ')[2]) <= 200
    assert '- A moved to the hook\n' in text
    measured = worst_cases(served)
    assert measured['success'] < measured['failure'] <= 9000
    assert measured['recovery'] <= 9000


def test_size_check_rejects_an_oversized_generation(tmp_path):
    artifact, manifest = build([('rule', BH, '- B stays here\n'), ('rule', AH, ('x' * 9001) + '\n')])
    digest = manifest['fragments'][0]['rules'][1]['sha256']
    corpus = corpus_of(artifact, manifest, f'[rule.{AH}]\nrule_sha256 = "{digest}"\n'
                       'when = [{ fact = "target.test_policy", in = ["off"] }]\n')
    output = render_home(corpus, parse(corpus.applicability), RAW)
    assert worst_cases(Served(output.generation, json.loads(output.manifest), corpus, RAW))['success'] > 9000
    root = write_tree(tmp_path, artifact, manifest, corpus.applicability)
    (root / CONTEXT).parent.mkdir()
    (root / CONTEXT).write_bytes(RAW)
    write_homes(root)
    problems, _ = check(root, 'working')
    assert any('9000' in p and 'success' in p for p in problems)
