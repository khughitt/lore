"""The home file and its manifest are one reproducible delivery."""
import json

import pytest

from lore.context import ContextError, EMPTY, check, select_text
from lore.context._applicability import parse
from lore.context._corpus import APPLICABILITY, load
from lore.context._facts import load_context
from lore.context._homes import render_home, routed, write_homes

from .conftest import A, AH, B, BH, C, CH, build, corpus_of, git, git_repo

HOME = {'schema': 1, 'name': 'claude', 'facts': {
    'actor.harness': {'value': 'claude-code', 'source': 'fixture'},
}}
RAW = json.dumps(HOME).encode()
CONTEXT = 'instructions/homes/claude.json'
FILE = 'instructions/homes/claude.md'
MANIFEST = 'instructions/homes/claude.manifest.json'


def example(extra='', *, a_test=None, a_hash=None, title='Tests'):
    artifact, manifest = build([
        ('rule', BH, '- B stays here\n'), ('text', f'\n## {title}\n\n'),
        ('rule', AH, '- A moved to the hook\n'), ('rule', CH, '- C stays here\n'),
    ])
    hashes = {r['id']: r['sha256'] for f in manifest['fragments'] for r in f['rules']}
    test = a_test or ('when = [{ fact = "target.test_policy", in = ["off"] }, '
                      '{ fact = "actor.harness", in = ["claude-code"] }]')
    entries = f'[rule.{AH}]\nrule_sha256 = "{a_hash or hashes[A]}"\n{test}\n'
    return artifact, manifest, entries + extra.format(b=hashes[B], c=hashes[C], a=A)


@pytest.mark.parametrize(('change', 'expected'), [
    ({}, (A,)),
    ({'a_hash': 'stale'}, ()),
    ({'a_test': 'when = [{ fact = "target.test_policy", in = ["off"] }]\ngoverns = ["run-tests"]'}, ()),
    ({'a_test': 'when = [{ fact = "target.test_policy", in = ["off"] }, '
                '{ fact = "actor.shell", in = ["bash"] }]'}, ()),
    ({'extra': f'\n[rule.{BH}]\nrule_sha256 = "{{b}}"\nrequires = ["{{a}}"]\n'}, ()),
    ({'extra': f'\n[rule.{BH}]\nrule_sha256 = "{{b}}"\naccompanies = ["{{a}}"]\n'}, ()),
])
def test_routes_only_independent_rules_decidable_with_checkout_facts(change, expected):
    corpus = corpus_of(*example(**change))
    assert routed(corpus, parse(corpus.applicability), load_context(HOME)) == expected


def test_home_partitions_and_places_exact_notice():
    corpus = corpus_of(*example())
    output = render_home(corpus, parse(corpus.applicability), RAW)
    manifest = json.loads(output.manifest)
    assert [r['id'] for r in manifest['routed']] == [A]
    generation = output.generation
    notice = (
        f'Checkout rules (lore generation {generation}) arrive from a Claude Code start hook in a block '
        'headed `Checkout rules for … (lore generation …):`. Before you review, brief or '
        'dispatch work for, run tests or builds in, or change a checkout, hold its block. The '
        f"start hook's block counts only when it names generation {generation}. For any other checkout, "
        f'or with no matching block, run `lore context checkout-rules --generation {generation} --path '
        '<checkout>` and follow what it prints. If that command is unavailable, read the full '
        'instructions, `instructions/AGENTS.md` in lore\'s registered checkout (`tasks resolve '
        'lore --json`, `results[0].root`).'
    )
    assert output.text.decode().splitlines() == ['- B stays here', '', '## Tests', '', notice, '- C stays here']
    assert manifest['home_file']['bytes'] == len(output.text)


def test_generation_tracks_every_input():
    base = corpus_of(*example())
    entries = parse(base.applicability)
    render = lambda data, ctx=RAW: render_home(data, parse(data.applicability), ctx)
    original = render(base)
    assert original == render(base)
    assert original.generation != render(base, RAW + b'\n').generation
    assert original.generation != render(corpus_of(*example(title='Different'))).generation
    assert original.generation != render(corpus_of(*example(a_hash='stale'))).generation
    assert original.generation != render_home(base, entries, RAW + b' ').generation


@pytest.fixture
def home_repo(tmp_path):
    root = git_repo(tmp_path / 'repo', *example())
    (root / CONTEXT).parent.mkdir()
    (root / CONTEXT).write_bytes(RAW)
    write_homes(root)
    git(root, 'add', '-A')
    git(root, 'commit', '-qm', 'home outputs')
    return root


def test_check_uses_one_staged_view_and_keeps_g2(home_repo):
    root = home_repo
    assert select_text(root, EMPTY)[0] == load(root).artifact
    (root / FILE).write_bytes(b'edited')
    assert check(root)[0]
    write_homes(root)
    assert not check(root)[0]
    with (root / APPLICABILITY).open('ab') as stream:
        stream.write(b'\n# staged input\n')
    git(root, 'add', APPLICABILITY)
    write_homes(root)
    assert not check(root, 'working')[0]
    assert check(root)[0]
    git(root, 'add', FILE, MANIFEST)
    assert not check(root)[0]


@pytest.mark.parametrize('fails_at', [1, 2])
def test_interrupted_write_preserves_whole_files_and_reruns(home_repo, monkeypatch, fails_at):
    import os
    import lore.context._homes as homes

    root = home_repo
    previous_manifest = (root / MANIFEST).read_bytes()
    previous_file = (root / FILE).read_bytes()
    (root / CONTEXT).write_bytes(RAW + b'\n')
    corpus = load(root, 'working')
    expected = render_home(corpus, parse(corpus.applicability), RAW + b'\n')
    move = os.replace
    calls = 0

    def interrupt(source, destination):
        nonlocal calls
        calls += 1
        if calls == fails_at:
            raise OSError('interrupted')
        return move(source, destination)

    with monkeypatch.context() as patch:
        patch.setattr(homes.os, 'replace', interrupt)
        with pytest.raises(ContextError, match='interrupted'):
            write_homes(root)
    assert (root / MANIFEST).read_bytes() == (previous_manifest if fails_at == 1 else expected.manifest)
    assert (root / FILE).read_bytes() == previous_file
    assert check(root)[0]
    write_homes(root)
    assert not check(root)[0]


@pytest.mark.parametrize('staged', [False, True])
def test_missing_home_context_cannot_leave_its_outputs_unchecked(home_repo, staged):
    root = home_repo
    (root / CONTEXT).unlink()
    if staged:
        git(root, 'add', CONTEXT)
    assert any(CONTEXT in problem for problem in check(root)[0])
