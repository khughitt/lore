"""Read the project, checkout and host facts used by session-start routing."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import tomllib

from . import _git

_STAGES = ('experimental', 'pre-release', 'supported')
_TARGETS = {'test', 'test-fast'}
_PROTECTED = {'test-one', 'test-full', 'setup', 'docs', 'check-hygiene'}
_PREFIX = re.compile(r'[a-z][a-z0-9_-]*')
_GUIDE = re.compile(r'^Code follows `(?:docs|tools)/code-organization\.md`\.'
                    r'|^Authority:[^\n]*`docs/code-organization\.md`', re.MULTILINE)
_FRONT_DOOR = re.compile(r'^@?test-fast(?:[ \t]+[^:\n]*)?:(?!=)', re.MULTILINE)
_IMPORT = re.compile(r'^[ \t]*import\??[ \t]+', re.MULTILINE)
_OUTSIDE = 'Git: outside a work tree'


def _known(value, source):
    return {'value': value, 'source': source}


def _unknown(reason):
    return {'value': None, 'reason': str(reason)}


def _registry_present(env):
    config = env.get('XDG_CONFIG_HOME')
    if config is None:
        home = env.get('HOME')
        if home is None:
            return False
        config = Path(home) / '.config'
    try:
        (Path(config) / 'tasks/projects.toml').lstat()
    except FileNotFoundError:
        return False
    return True


def _where(path, env):
    program = shutil.which('tasks', path=env.get('PATH') or '')
    if program is None:
        raise FileNotFoundError('tasks is not on PATH')
    result = subprocess.run([program, 'where', str(path), '--json'], env=env,
                            capture_output=True, timeout=2)
    try:
        answer = json.loads(result.stderr if result.returncode else result.stdout)
        if not isinstance(answer, dict):
            raise ValueError('expected an object')
        if result.returncode or 'error' in answer:
            detail = answer.get('error')
            raise ValueError(detail.get('detail') or detail.get('kind') if isinstance(detail, dict)
                             else f'exit {result.returncode}')
        project = answer['project']
        if project is not None and (
            not isinstance(project, dict) or not isinstance(project.get('root'), str)
            or not project['root'] or not isinstance(project.get('prefix'), str) or not project['prefix']
            or type(project.get('linked')) is not bool
        ):
            raise ValueError('invalid project fields')
    except (ValueError, KeyError) as error:
        raise ValueError(f'tasks where: {error}') from None
    return project


def _git_top(path, env):
    result = _git.run(path, 'rev-parse', '--show-toplevel', env=env)
    if result.returncode:
        if b'not a git repository' in result.stderr:
            return None
        raise ValueError(result.stderr.decode(errors='replace').strip() or 'git rev-parse failed')
    return Path(result.stdout.decode(errors='surrogateescape').removesuffix('\n'))


def _policy_file(top):
    path = top / '.tt.toml'
    try:
        policy = tomllib.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        if path.is_symlink():
            raise ValueError('.tt.toml symlink has no readable target') from None
        return None
    if set(policy) != {'automatic_broad', 'broad_targets'} or type(policy['automatic_broad']) is not bool:
        raise ValueError('.tt.toml must define only boolean automatic_broad and broad_targets')
    targets = policy['broad_targets']
    if (not isinstance(targets, list) or not targets
            or any(not isinstance(t, str) or not t.strip() for t in targets)
            or len(set(targets)) != len(targets)):
        raise ValueError('.tt.toml broad_targets must be a nonempty list of unique target names')
    if any(t in _PROTECTED or t.startswith('hook-') for t in targets):
        raise ValueError('.tt.toml broad_targets contains a protected focused or mandatory target')
    return policy


def _test_policy(top, project, where_error, env):
    """Mirror vendored tt's automatic decisions for test and test-fast."""
    if top is None:
        return _known('broad', _OUTSIDE)
    policy = _policy_file(top)
    if policy is not None:
        disabled = _TARGETS.intersection(policy['broad_targets']) if not policy['automatic_broad'] else set()
        if disabled and disabled != _TARGETS:
            return _unknown('.tt.toml disables only one of test and test-fast')
        return _known('off' if disabled else 'broad', 'Git top-level .tt.toml')
    if where_error is not None:
        if not isinstance(where_error, OSError) or _registry_present(env):
            return _unknown(where_error)
    if project is None:
        return _known('broad', 'tt default outside a registered project')
    if (type(project.get('registered')) is not bool or type(project.get('retired')) is not bool
            or 'stage' not in project):
        return _unknown('tasks where lacks stage policy fields')
    if not project['registered'] or project['retired']:
        return _known('broad', 'tt default outside an active registered project')
    stage = project['stage']
    if project.get('stage_error') or stage not in _STAGES:
        return _unknown(project.get('stage_error') or 'tasks where lacks a valid project stage')
    return _known('broad' if stage == 'supported' else 'off', f'project stage {stage}')


def _front_door(text):
    if _FRONT_DOOR.search(text):
        return True
    if _IMPORT.search(text):
        raise ValueError('justfile imports may define test-fast')
    return False


def _text_fact(top, names, predicate):
    for name in names:
        path = top / name
        try:
            return _known(bool(predicate(path.read_text(encoding='utf-8'))), f'Git top-level {name}')
        except FileNotFoundError:
            if path.is_symlink():
                return _unknown(f'{name} symlink has no readable target')
        except (OSError, ValueError) as error:
            return _unknown(error)
    return _known(False, f'No {names[0]} at the Git top level')


def checkout_facts(path, env):
    path = Path(path).resolve()
    facts = {'host.host_budget': _known(bool(shutil.which('host-budget', path=env.get('PATH') or '')), 'PATH')}
    try:
        project, where_error = _where(path, env), None
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        project, where_error = None, error

    project_reason = where_error or 'no registered project reported by tasks where'
    facts['target.project'] = (_known(project['prefix'], 'tasks where')
                               if project and _PREFIX.fullmatch(project['prefix']) else _unknown(project_reason))
    stage = project.get('stage') if project and not project.get('stage_error') else None
    facts['target.stage'] = (_known(stage, 'tasks where') if stage in _STAGES
                             else _unknown(where_error or 'tasks where did not report a valid stage'))

    try:
        top = _git_top(path, env)
    except (OSError, ValueError) as error:
        for name in ('test_policy', 'code_guide', 'test_front_door'):
            facts[f'target.{name}'] = _unknown(error)
        return facts

    try:
        facts['target.test_policy'] = _test_policy(top, project, where_error, env)
    except (OSError, ValueError) as error:
        facts['target.test_policy'] = _unknown(error)
    facts['target.code_guide'] = (_text_fact(top, ('AGENTS.md',), _GUIDE.search)
                                  if top else _known(False, _OUTSIDE))
    facts['target.test_front_door'] = (_text_fact(top, ('justfile', 'Justfile', '.justfile'), _front_door)
                                       if top else _known(False, _OUTSIDE))
    return facts


def label(facts, path):
    if facts.get('target.test_policy', {}).get('source') == _OUTSIDE:
        return 'a directory outside Git'
    prefix = facts.get('target.project', {}).get('value')
    return prefix[:32] if isinstance(prefix, str) and _PREFIX.fullmatch(prefix) else 'an unregistered checkout'
