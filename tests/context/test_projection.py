"""Projection measures the candidate home and adds the existing hook mean."""
import json

import pytest

from lore.context._applicability import parse, with_reviewed
from lore.context._homes import write_homes

from .conftest import A, write_tree
from .test_commands import lore
from .test_homes import CONTEXT, FILE, MANIFEST, RAW, example
from .test_serving import POINTER, policy


@pytest.fixture
def candidate(repo):
    artifact, manifest, text = example()
    hashes = {r['id']: r['sha256'] for f in manifest['fragments'] for r in f['rules']}
    reviewed = with_reviewed(text, parse(text.encode()), hashes, [A])
    write_tree(repo, artifact, manifest, reviewed)
    (repo / CONTEXT).parent.mkdir()
    (repo / CONTEXT).write_bytes(RAW)
    write_homes(repo)
    return repo


def projection(root, data):
    cells = root / 'cells.json'
    cells.write_text(json.dumps(data))
    return lore(root, 'project', '--home', 'claude', '--cells', str(cells), '--json')


def test_projection_measures_both_policy_cells(candidate):
    root = candidate
    result = projection(root, [
        dict(name='off', facts=policy('off'), preexisting_hook_mean=1627.25),
        dict(name='broad', facts=policy('broad'), preexisting_hook_mean=2307.625),
    ])
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    manifest = json.loads((root / MANIFEST).read_bytes())
    assert report['generation'] == manifest['generation']
    assert report['inputs'] == manifest['inputs']
    heading = f'Checkout rules for an unregistered checkout (lore generation {report["generation"]}):\n'
    expected = [(heading + '- A moved to the hook\n' + POINTER + '\n', 1627.25),
                (heading + POINTER + '\n', 2307.625)]
    for cell, (block, mean) in zip(report['cells'], expected, strict=True):
        assert cell['F'] == len((root / FILE).read_bytes())
        assert cell['B'] == len(block.encode())
        assert cell['replaced'] == 0
        assert cell['H'] == mean + len(block.encode())
        assert cell['U'] == cell['F'] + mean + len(block.encode())


@pytest.mark.parametrize('change', [
    {'preexisting_hook_mean': True}, {'preexisting_hook_mean': -1}, {'preexisting_hook_mean': float('nan')},
    {'facts': {'actor.harness': {'value': 'pi', 'source': 'fixture'}}}, {'name': ''},
])
def test_projection_refuses_malformed_cells(candidate, change):
    cell = dict(name='off', facts=policy('off'), preexisting_hook_mean=0)
    cell.update(change)
    result = projection(candidate, [cell])
    assert result.returncode == 1 and b'lore context:' in result.stderr
    assert not result.stdout


def test_projection_refuses_a_stale_home(candidate):
    (candidate / FILE).write_bytes(b'wrong home file')
    result = projection(candidate, [dict(name='off', facts=policy('off'), preexisting_hook_mean=0)])
    assert result.returncode == 1 and b'stale' in result.stderr


def test_projection_names_the_cell_for_a_malformed_label_fact(candidate):
    cell = dict(name='malformed', facts={'target.project': None}, preexisting_hook_mean=0)
    result = projection(candidate, [cell])
    assert result.returncode == 1
    assert b'lore context: cell 1 (malformed): fact target.project must be an object' in result.stderr
    assert b'Traceback' not in result.stderr
