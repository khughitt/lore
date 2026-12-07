"""The native hook provides a block or a visible recovery without blocking Claude Code."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib

import pytest

from lore._hooks import INPUT_LIMIT
from lore.context._homes import write_homes
from lore.context._serving import units

from .conftest import ROOT, _git_env, git_repo
from .test_generations import tools_env
from .test_homes import CONTEXT, MANIFEST, RAW, example


@pytest.fixture
def hook_setup(tmp_path):
    root = git_repo(tmp_path / 'repo', *example())
    (root / CONTEXT).parent.mkdir()
    (root / CONTEXT).write_bytes(RAW)
    write_homes(root)
    return root, tools_env(tmp_path, root)


def call_hook(env, raw, launcher=ROOT / 'bin/lore'):
    if isinstance(raw, dict):
        raw = json.dumps(raw).encode()
    return subprocess.run([sys.executable, str(launcher), 'hook', 'checkout-rules'],
                          input=raw, env=env, capture_output=True)


def context(result, event='SessionStart'):
    assert result.returncode == 0, result.stderr
    output = json.loads(result.stdout)['hookSpecificOutput']
    assert output['hookEventName'] == event
    text = output['additionalContext']
    assert units(text) <= 9000
    return text


@pytest.mark.parametrize(('event', 'agent'), [
    ('SessionStart', None), ('SubagentStart', 'general-purpose'),
    ('SubagentStart', 'unknown-custom-agent'), ('SubagentStart', None),
    ('SubagentStart', 'Explore'), ('SubagentStart', 'Plan'),
])
def test_native_payloads(hook_setup, event, agent):
    root, env = hook_setup
    payload = dict(hook_event_name=event, cwd=str(root))
    if agent is not None:
        payload['agent_type'] = agent
    result = call_hook(env, payload)
    if agent in ('Explore', 'Plan'):
        assert result.returncode == 0 and not result.stdout
    else:
        text = context(result, event)
        assert 'Checkout rules for an unregistered checkout' in text
        assert 'A moved to the hook' in text


@pytest.mark.parametrize('raw', [
    b'not json', b' ' * (INPUT_LIMIT + 1), b'{"cwd":"/","cwd":"/","hook_event_name":"SessionStart"}',
    b'{"cwd":"relative","hook_event_name":"SessionStart"}',
])
def test_invalid_payload_is_visible(hook_setup, raw):
    _, env = hook_setup
    assert 'Checkout rules unavailable' in context(call_hook(env, raw))


def test_unusable_corpus_missing_tasks_and_degraded_applicability(hook_setup):
    root, env = hook_setup
    payload = dict(hook_event_name='SessionStart', cwd=str(root))
    with (root / 'instructions/applicability.toml').open('ab') as stream:
        stream.write(b'\ninvalid=\n')
    degraded = context(call_hook(env, payload))
    assert 'Checkout rules degraded' in degraded and 'A moved to the hook' in degraded

    (root / MANIFEST).write_bytes(b'corrupt')
    unusable = context(call_hook(env, payload))
    assert f'`{root}/instructions/AGENTS.md`' in unusable
    assert 'A moved to the hook' not in unusable

    (Path(env['PATH']) / 'tasks').unlink()
    missing = context(call_hook(env, payload))
    assert 'registered lore root' in missing
    assert 'Checkout rules unavailable' in missing


@pytest.mark.parametrize('event', ['SessionStart', 'SubagentStart'])
def test_failed_import_prints_the_native_recovery_line(tmp_path, hook_setup, event):
    root, env = hook_setup
    broken = tmp_path / 'broken'
    (broken / 'bin').mkdir(parents=True)
    (broken / 'src/lore').mkdir(parents=True)
    (broken / 'src/lore/__init__.py').touch()
    (broken / 'src/lore/cli.py').write_text('raise RuntimeError("broken package in fixture")\n')
    launcher = broken / 'bin/lore'
    shutil.copyfile(ROOT / 'bin/lore', launcher)
    text = context(call_hook(env, {'hook_event_name': event, 'cwd': str(root)}, launcher), event)
    assert 'broken package in fixture' in text
    assert f'`{broken}/instructions/AGENTS.md`' in text


def test_skipped_child_types_match_the_hq_probe(tmp_path):
    from lore.context._start_hook import NO_HOME_TYPES

    env = _git_env(tmp_path)
    env['XDG_CONFIG_HOME'] = str(tmp_path / '.config')
    # The registered lore checkout is first in the linked worktree's porcelain output.
    entries = subprocess.run(['git', '-C', str(ROOT), 'worktree', 'list', '--porcelain', '-z'],
                             env=env, check=True, capture_output=True).stdout
    checkout = Path(entries.split(b'\0', 1)[0].decode().removeprefix('worktree '))
    path = checkout.parent / 'hq/facts/capabilities.toml'
    if not path.is_file():
        pytest.skip('hq capability facts are unavailable beside the lore checkout')
    notes = tomllib.loads(path.read_text())
    note = notes['facts']['subagent-ambient-context']['harness']['claude-code']['note']
    assert 'load neither the global CLAUDE.md nor project memory' in note
    observed = note.split('load neither the global CLAUDE.md nor project memory: ', 1)[1].split(' were observed', 1)[0]
    assert NO_HOME_TYPES <= set(observed.split(' and '))
