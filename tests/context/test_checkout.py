"""Checkout facts agree with the vendored tt decision for each automatic test target."""
import importlib.machinery
import importlib.util
import json
import os
import shutil
import sys

import pytest

from lore.context._checkout import checkout_facts, label

from .conftest import ROOT, _git_env, git

PROJECT = dict(root='/fixture', prefix='fixture', linked=False, registered=True,
               retired=False, stage='pre-release')
MISSING = object()
NO_TASKS = object()


@pytest.fixture
def checkout(tmp_path):
    root = tmp_path / 'repo'
    root.mkdir()
    home = tmp_path / 'home'
    home.mkdir()
    binaries = tmp_path / 'bin'
    binaries.mkdir()
    (binaries / 'git').symlink_to(shutil.which('git'))
    env = _git_env(home)
    env['PATH'] = str(binaries)
    env['XDG_CONFIG_HOME'] = str(home / '.config')
    return root, binaries, env


def init_git(root, env):
    git(root, 'init', '-q', '-b', 'main', env=env)
    assert os.fsdecode(git(root, 'rev-parse', '--show-toplevel', env=env)).strip() == str(root.resolve())
    admin = os.fsdecode(git(root, 'rev-parse', '--absolute-git-dir', env=env)).strip()
    assert (root / '.git').resolve() == (root / admin).resolve()


def fake_tasks(binaries, answer):
    script = binaries / 'tasks'
    content = f'#!{sys.executable}\nimport sys\nassert sys.argv[1] == "where"\n'
    if answer == 'error':
        content += 'print(\'{"error":{"kind":"unavailable","detail":"fixture refused"}}\', file=sys.stderr)\nsys.exit(1)\n'
    else:
        content += f'print({json.dumps({"project": answer})!r})\n'
    script.write_text(content)
    script.chmod(0o755)


@pytest.fixture
def tt(monkeypatch, checkout):
    loader = importlib.machinery.SourceFileLoader('tt_oracle', str(ROOT / 'tools/tt'))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    monkeypatch.setattr(module, '_git_env', lambda: checkout[2])
    return module


@pytest.mark.parametrize(('policy', 'project', 'registry', 'inside', 'expected'), [
    ('enabled', PROJECT, True, True, 'broad'),
    ('both', PROJECT, True, True, 'off'),
    ('neither', PROJECT, True, True, 'broad'),
    ('partial', PROJECT, True, True, None),
    ('bad', PROJECT, True, True, None),
    ('directory', PROJECT, True, True, None),
    ('dangling', PROJECT, True, True, None),
    ('protected', PROJECT, True, True, None),
    (MISSING, NO_TASKS, False, False, 'broad'),
    (MISSING, dict(PROJECT, stage='supported'), True, True, 'broad'),
    (MISSING, dict(PROJECT, stage='experimental'), True, True, 'off'),
    (MISSING, PROJECT, True, True, 'off'),
    (MISSING, dict(PROJECT, stage=''), True, True, None),
    (MISSING, {k: v for k, v in PROJECT.items() if k != 'stage'}, True, True, None),
    (MISSING, dict(PROJECT, registered=False), True, True, 'broad'),
    (MISSING, dict(PROJECT, retired=True), True, True, 'broad'),
    (MISSING, NO_TASKS, False, True, 'broad'),
    (MISSING, NO_TASKS, True, True, None),
    (MISSING, 'error', True, True, None),
    (MISSING, 'error', False, True, None),
    (MISSING, None, True, True, 'broad'),
], ids=[
    'enabled', 'both', 'neither', 'partial', 'bad', 'unreadable', 'dangling', 'protected',
    'outside-git', 'supported', 'experimental', 'pre-release', 'invalid-stage', 'missing-stage',
    'unregistered', 'retired', 'no-registry', 'no-tasks-with-registry', 'where-error',
    'where-error-without-registry', 'no-project',
])
def test_policy_matches_tt(checkout, tt, policy, project, registry, inside, expected):
    root, binaries, env = checkout
    if inside:
        init_git(root, env)
    if project is not NO_TASKS:
        fake_tasks(binaries, project)
    if registry:
        registry_file = root.parent / 'home/.config/tasks/projects.toml'
        registry_file.parent.mkdir(parents=True)
        registry_file.touch()
    policy_file = root / '.tt.toml'
    targets = {'enabled':['test'], 'both':['test', 'test-fast'], 'neither':['check-code'],
               'partial':['test'], 'protected':['test-one']}
    if policy in targets:
        policy_file.write_text(f'automatic_broad = {str(policy == "enabled").lower()}\n'
                               f'broad_targets = {json.dumps(targets[policy])}\n')
    elif policy == 'dangling':
        policy_file.symlink_to('missing')
    elif policy == 'bad':
        policy_file.write_bytes(b'\xff\n')
    elif policy == 'directory':
        policy_file.mkdir()
    try:
        actual_policy, _ = tt.effective_policy(root, env)
        outcomes = {tt.execution_decision(t, actual_policy, env)[0] for t in ('test', 'test-fast')}
        oracle = {frozenset({'skipped'}): 'off', frozenset({'ran'}): 'broad'}.get(frozenset(outcomes))
    except ValueError:
        oracle = None
    assert oracle == expected
    result = checkout_facts(root, dict(env, TT_FORCE='1'))['target.test_policy']
    assert result['value'] == oracle
    assert result['reason' if oracle is None else 'source']


@pytest.mark.parametrize(('guide', 'expected'), [
    ('Code follows `docs/code-organization.md`.\n', True),
    ('Code follows `tools/code-organization.md`. Family note.\n', True),
    ('Authority: `docs/code-organization.md`, `docs/other.md`\n', True),
    ('## Layout\n- `docs/code-organization.md`\n', False),
    (None, False),
])
def test_code_guide_adoption(checkout, guide, expected):
    root, _, env = checkout
    init_git(root, env)
    if guide is not None:
        (root / 'AGENTS.md').write_text(guide)
    assert checkout_facts(root, env)['target.code_guide']['value'] == expected


def test_front_door_budget_project_and_label(checkout):
    root, binaries, env = checkout
    init_git(root, env)
    fake_tasks(binaries, dict(PROJECT, prefix='p' * 200))
    facts = checkout_facts(root, env)
    assert facts['target.stage']['value'] == 'pre-release'
    assert facts['target.test_front_door']['value'] is False
    assert facts['host.host_budget']['value'] is False
    assert label(facts, root) == 'p' * 32
    (root / 'justfile').write_text('test-fast-x:\n    true\n')
    assert checkout_facts(root, env)['target.test_front_door']['value'] is False
    (root / 'justfile').write_text('test-fast:\n    true\n')
    (binaries / 'host-budget').symlink_to(sys.executable)
    facts = checkout_facts(root, env)
    assert facts['target.test_front_door']['value'] is True
    assert facts['host.host_budget']['value'] is True
    assert facts['target.project']['value'] == 'p' * 200
    fake_tasks(binaries, 'error')
    facts = checkout_facts(root, env)
    for name in ('target.project', 'target.stage'):
        assert facts[name]['value'] is None
        assert 'fixture refused' in facts[name]['reason']
    assert label(facts, root) == 'an unregistered checkout'


@pytest.mark.parametrize(('source', 'expected'), [
    ('@test-fast:\n    true\n', True),
    ('import "shared.just"\n', None),
    ('import? "shared.just"\n', None),
])
def test_front_door_handles_quiet_recipes_and_preserves_guidance_for_imports(checkout, source, expected):
    root, _, env = checkout
    init_git(root, env)
    (root / 'justfile').write_text(source)
    (root / 'shared.just').write_text('test-fast:\n    true\n')
    result = checkout_facts(root, env)['target.test_front_door']
    assert result['value'] is expected
    if expected is None:
        assert 'import' in result['reason']
