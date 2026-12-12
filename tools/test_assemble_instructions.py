"""Exercise the assembler's observable bytes, ownership and Git-view boundaries."""
from copy import deepcopy
import importlib.machinery
import importlib.util
import json
import hashlib
import re
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from lore import _projects  # noqa: E402
IDS = ['core', 'refactoring', 'git', 'profiles', 'design-docs', 'communication',
       'decisions', 'processes', 'tests', 'shell', 'outcome-notes', 'trials', 'feedback', 'projects']
CATALOG_IDS = IDS[:6] + ['notation', 'statements'] + IDS[6:]
ADAPTABLE_IDS = {'statements'}
# Fixture repositories ignore the host's global and system Git config and its hooks.
HERMETIC_GIT = {'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'}


def isolated_env(home, **extra):
    """A fixture subprocess's environment, built key by key: the host's PATH, a HOME the
    test owns and hermetic Git, never the inherited environment or a copy of it."""
    return {'PATH': os.environ['PATH'], 'HOME': str(home), **HERMETIC_GIT, **extra}


GIT_ENV: dict[str, str]  # bound per test by `home`; unbound outside a test

# The fixture `tasks` answers resolver queries from the world's reply file and accepts `check`.
FAKE_TASKS = f'''#!{sys.executable}
import json, os, sys
if sys.argv[1:2] == ['check']: sys.exit(0)
key = ' '.join(sys.argv[1:])
replies = json.load(open(os.environ['LORE_FIXTURE_RESOLVER']))
if key not in replies:
    sys.stderr.write('unexpected tasks query: ' + key + chr(10)); sys.exit(4)
print(json.dumps(replies[key]))
'''


def resolver_row(base, prefix, profile='personal', checkout=None, **identity):
    store = base / 'records'
    checkout = str(checkout or base / prefix)
    return {'input': prefix, 'kind': 'prefix', 'status': 'resolved', 'prefix': prefix, 'root': checkout,
            'records': str(store / prefix),
            'entry': {'config': str(store / prefix / 'tasks/.config.toml'), 'records': str(store / prefix),
                      'checkout': checkout, 'kind': 'detached', 'profile': profile, 'aliases': [], **identity}}


def resolver_rows(base):
    """The world's records entries: lore and ops with feedback scopes, an aliased project,
    a retired one with a successor, and a private one the global block leaves out."""
    return [
        resolver_row(base, 'lore', name='lore', purpose='Agent context', feedback='The global instructions.'),
        resolver_row(base, 'ops', name='ops', purpose='Shared tooling', feedback='Shared tooling in bin/.'),
        resolver_row(base, 'mind6', name='mindful v6', aliases=['mindful'], purpose='Thought store'),
        resolver_row(base, 'mind3', name='mindful v3', purpose='Old store',
                     retired={'date': '2026-10-04', 'successor': 'mind6', 'reason': 'replaced'}),
        resolver_row(base, 'secret', profile='work', name='secret', purpose='Hidden work project',
                     feedback='Secret work tooling.'),
        resolver_row(base, 'oldwork', profile='work', name='oldwork', purpose='Retired work project',
                     retired={'date': '2026-01-01', 'successor': 'secret', 'reason': 'replaced'})]


def write_resolver(base, rows):
    lore = next(r for r in rows if r['prefix'] == 'lore')
    replies = {'resolve lore --json': {'results': [lore], 'warnings': []},
               'resolve --all --json': {'results': rows, 'warnings': []}}
    (base / 'config/resolver.json').write_text(json.dumps(replies))


def read_rows(world):
    return json.loads((world.config.parent / 'resolver.json').read_text())['resolve --all --json']['results']


def world_block(rows):
    """The Projects block the world's resolver renders: every non-work entry."""
    return _projects.render({r['prefix']: r['entry'] for r in rows if r['entry']['profile'] != 'work'})


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    path = tmp_path / 'home'
    path.mkdir()
    monkeypatch.setitem(globals(), 'GIT_ENV', isolated_env(path))
    return path


def git(root, *args, env=None):
    """Run Git in a fixture repository; `env` defaults to the running test's GIT_ENV."""
    return subprocess.run(['git', '-C', str(root), *args], check=True, capture_output=True,
                          env=GIT_ENV if env is None else env).stdout


def commit_all(repo, env=None):
    run = lambda *args: git(repo, *args, env=env)
    run('init', '-q', '-b', 'main')
    assert Path(run('rev-parse', '--show-toplevel').decode().strip()).resolve() == repo.resolve()
    assert Path(run('rev-parse', '--absolute-git-dir').decode().strip()).resolve().is_relative_to(repo.resolve())
    run('config', 'user.name', 'Assembly fixture')
    run('config', 'user.email', 'assembly-fixture@example.invalid')
    run('config', 'core.hooksPath', 'fixture-no-hooks')
    run('config', 'commit.gpgsign', 'false')
    run('add', '.')
    run('commit', '-q', '-m', 'test: bootstrap sources without manifest')


def invoke(world, *args):
    return subprocess.run([sys.executable, str(world.root / 'bin/assemble-instructions'), *args],
                          cwd=world.root, env=world.env, capture_output=True)


def build(world, command='write', *args):
    return invoke(world, command, *args)


def build_world(base, home):
    """Build a reference world under `base`: lore, ops and records repositories and a
    tasks registry. Git runs under `home`'s hermetic environment, not a test's."""
    git_env = isolated_env(home)
    root, ops, store = base / 'lore', base / 'ops', base / 'records'
    shutil.copytree(ROOT / 'instructions', root / 'instructions')
    (root / 'instructions/AGENTS.manifest.json').unlink(missing_ok=True)
    shutil.rmtree(root / 'instructions/rules', ignore_errors=True)
    # Applicability entries name today's rule ids, which the reference world replaces.
    (root / 'instructions/applicability.toml').unlink(missing_ok=True)
    # Home files are rendered from today's corpus, so they would be stale against the reference one.
    shutil.rmtree(root / 'instructions/homes', ignore_errors=True)
    # Reference worlds use immutable initial policy, not today's editable prose.
    baseline = (ROOT / 'tools/fixtures/instruction-assembly/baseline.md').read_bytes()
    boundary = baseline.index(b'<!-- ops:projects start')
    cuts = [m.start() for m in re.finditer(rb'^## ', baseline[:boundary], re.M)] + [boundary]
    historical = {name: baseline[a:b][:-1] for name, a, b in zip(IDS[:-1], cuts, cuts[1:])}
    # Fragments cataloged after version one leave the reference world.
    path = root / 'instructions/assembly.toml'
    head, *blocks = path.read_text().split('\n[[fragments]]\n')
    path.write_text('\n[[fragments]]\n'.join([head] + [
        block for block in blocks if tomllib.loads('[[fragments]]\n' + block)['fragments'][0]['id'] in IDS]))
    catalog = tomllib.loads(path.read_text())
    for fragment in catalog['fragments']:
        if fragment['owner'] == 'lore' and 'generated' not in fragment:
            (root / fragment['source']).write_bytes(historical[fragment['id']])
    shutil.copytree(ROOT / 'tools/fixtures/instruction-assembly', root / 'tools/fixtures/instruction-assembly')
    (root / 'bin').mkdir()
    if (ROOT / 'bin/assemble-instructions').exists():
        shutil.copy(ROOT / 'bin/assemble-instructions', root / 'bin/assemble-instructions')
    driver = ROOT / 'tools/instruction-assembly-proof-driver.py'
    if driver.exists():
        shutil.copy(driver, root / 'tools/instruction-assembly-proof-driver.py')
    module = load_assembler(SimpleNamespace(root=root))
    directory = root / 'instructions/rules'; directory.mkdir()
    for fragment in catalog['fragments']:
        if fragment['owner'] != 'lore' or 'generated' in fragment: continue
        source = root / fragment['source']; original = source.read_bytes()
        rid = 'rule:' + hashlib.md5(fragment['id'].encode()).hexdigest()
        source.write_bytes(marked(rid, original))
        record = module.new_rule_record(rid, fragment['id'], original)
        (directory / (rid[5:] + '.json')).write_bytes(module.manifest_bytes(record))
    initial = (root / 'tools/fixtures/instruction-assembly/initial.md').read_bytes()
    projects = initial[initial.index(b'<!-- ops:projects start'):]
    # The version-one Projects input stays in ops for the historical proofs.
    (ops / 'instructions/fragments').mkdir(parents=True)
    (ops / 'instructions/fragments/projects.md').write_bytes(projects)
    # The current Projects fragment is lore's, generated from the resolver.
    shutil.copytree(ROOT / 'src/lore', root / 'src/lore', ignore=shutil.ignore_patterns('__pycache__'))
    (root / 'profiles').mkdir()
    shutil.copy(ROOT / 'profiles/profiles.toml', root / 'profiles/profiles.toml')
    config = base / 'config/tasks'
    config.mkdir(parents=True)
    (base / 'config/bin').mkdir()
    (base / 'config/bin/tasks').write_text(FAKE_TASKS)
    (base / 'config/bin/tasks').chmod(0o755)
    rows = resolver_rows(base)
    write_resolver(base, rows)
    block = world_block(rows)
    (root / 'instructions/fragments/projects.md').write_bytes(block)
    initial = initial[:initial.index(b'<!-- ops:projects start')] + block
    # Evidence owned by lore:records or ops:records lives in a records directory inside a records repository.
    (config / 'projects.toml').write_text('[projects]\nops = ' + json.dumps(str(ops)) +
                                          '\nlore = ' + json.dumps(str(base / 'wrong-lore')) +
                                          '\n[records]\nlore = ' + json.dumps(str(store / 'lore')) +
                                          '\nops = ' + json.dumps(str(store / 'ops')) + '\n')
    directories = {'lore': root, 'ops': ops, 'lore:records': store / 'lore', 'ops:records': store / 'ops'}
    (store / 'lore').mkdir(parents=True)
    (store / 'ops').mkdir(parents=True)
    for fragment in catalog['fragments']:
        for evidence in fragment['evidence']:
            if evidence['path'] in ('none recorded', 'n/a'): continue
            file = directories[evidence['owner']] / evidence['path']
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text('Disposable historical evidence.\n')
    (store / 'lore/.keep').touch()
    (store / 'lore/profiles.toml').write_text('')
    for repo in (root, ops, store):
        commit_all(repo, git_env)
    heads = {'lore': git(root, 'rev-parse', 'HEAD', env=git_env).decode().strip(),
             'ops': git(ops, 'rev-parse', 'HEAD', env=git_env).decode().strip(),
             'lore:records': git(store, 'rev-parse', 'HEAD', env=git_env).decode().strip(),
             'ops:records': git(store, 'rev-parse', 'HEAD', env=git_env).decode().strip()}
    path = root / 'instructions/assembly.toml'
    text = path.read_text()
    for fragment in catalog['fragments']:
        for evidence in fragment['evidence']:
            if evidence['path'] in ('none recorded', 'n/a'): continue
            text = text.replace('revision = ' + json.dumps(evidence['revision']),
                                'revision = ' + json.dumps(heads[evidence['owner']]))
    path.write_text(text)
    return SimpleNamespace(root=root, ops=ops, store=store, config=config,
                           env=world_env(base, home), initial=initial)


def world_env(base, home):
    return isolated_env(home, XDG_CONFIG_HOME=str(base / 'config'),
                        PATH=str(base / 'config/bin') + os.pathsep + os.environ['PATH'],
                        LORE_FIXTURE_RESOLVER=str(base / 'config/resolver.json'))


@pytest.fixture(scope='session')
def world_template(tmp_path_factory):
    """One reference world per session (per xdist worker), copied into each test."""
    base = tmp_path_factory.mktemp('world-template')
    home = base / 'home'
    home.mkdir()
    return build_world(base, home)


WORLD_PARTS = ('lore', 'ops', 'records', 'config')


def copy_world(template, base, home):
    """Copy `template`'s world under `base` and point its registry at the copy. Refuses a
    copy in which any file still names the template's directory."""
    source = template.root.parent
    for part in WORLD_PARTS:
        shutil.copytree(source / part, base / part, symlinks=True)
    config = base / 'config/tasks'
    store = base / 'records'
    (config / 'projects.toml').write_text(
        '[projects]\nops = ' + json.dumps(str(base / 'ops')) +
        '\nlore = ' + json.dumps(str(base / 'wrong-lore')) +
        '\n[records]\nlore = ' + json.dumps(str(store / 'lore')) +
        '\nops = ' + json.dumps(str(store / 'ops')) + '\n')
    write_resolver(base, resolver_rows(base))
    stale = os.fsencode(source)
    for part in WORLD_PARTS:
        for path in sorted((base / part).rglob('*')):
            if path.is_file() and not path.is_symlink() and stale in path.read_bytes():
                raise AssertionError(f'world copy still names its template: {path.relative_to(base)}')
    return SimpleNamespace(root=base / 'lore', ops=base / 'ops', store=store, config=config,
                           env=world_env(base, home), initial=template.initial)


@pytest.fixture
def world(tmp_path, home, world_template):
    return copy_world(world_template, tmp_path, home)


def outputs(world):
    return tuple((world.root / path).read_bytes() for path in
                 ('instructions/AGENTS.md', 'instructions/AGENTS.manifest.json'))


def change_evidence(world, **changes):
    path = world.root / 'instructions/assembly.toml'
    text = path.read_text()
    prefix, marker, remainder = text.partition('[[fragments.evidence]]\n')
    body, next_marker, suffix = remainder.partition('[[fragments]]')
    for key, value in changes.items():
        body = re.sub(r'^' + key + r' = .*$', lambda _: key + ' = ' + json.dumps(value), body, flags=re.M)
    path.write_text(prefix + marker + body + next_marker + suffix)
    return tomllib.loads(body)


def lore_evidence(world):
    """Point the first evidence at a committed lore file, whatever owners the real catalog uses."""
    file = world.root / 'docs/evidence.md'
    file.parent.mkdir(exist_ok=True)
    file.write_text('Disposable historical evidence.\n')
    git(world.root, 'add', 'docs/evidence.md')
    git(world.root, 'commit', '-q', '-m', 'test: add lore-owned evidence')
    return change_evidence(world, owner='lore', path='docs/evidence.md',
                           revision=git(world.root, 'rev-parse', 'HEAD').decode().strip())


@pytest.mark.parametrize('command', ['render', 'render --manifest', 'write', 'check'])
@pytest.mark.parametrize('status', ['recorded', 'none recorded', 'n/a'])
@pytest.mark.parametrize('bad', ['missing-commit', 'blob', 'mutable', 'abbreviated', 'missing-path', 'tree'])
def test_invalid_concrete_evidence_is_rejected_before_output(world, command, status, bad):
    lore_evidence(world)
    assert build(world).returncode == 0
    before = outputs(world)
    evidence = change_evidence(world, status=status)
    if bad == 'missing-commit': evidence['revision'] = '0' * 40
    elif bad == 'blob':
        evidence['revision'] = git(world.root, 'rev-parse', 'HEAD:' + evidence['path']).decode().strip()
    elif bad == 'mutable': evidence['revision'] = 'HEAD'
    elif bad == 'abbreviated': evidence['revision'] = evidence['revision'][:12]
    elif bad == 'tree': evidence['path'] = 'docs'
    else:
        evidence['path'] = 'disk-only.md'
        (world.root / evidence['path']).write_text('Not in the historical commit.\n')
    change_evidence(world, **evidence)
    result = build(world, *command.split())
    assert result.returncode == 1, result.stdout
    assert b'evidence' in result.stderr
    for key in ('owner', 'revision', 'path'):
        assert evidence[key].encode() in result.stderr
    assert not result.stdout
    assert outputs(world) == before


@pytest.mark.parametrize('path,revision', [
    ('none recorded', 'HEAD'), ('n/a', 'HEAD'),
    ('docs/instruction-provenance.md', 'none recorded'),
    ('docs/instruction-provenance.md', 'n/a'), ('none recorded', 'n/a')])
def test_malformed_evidence_sentinel_pairs_are_rejected(world, path, revision):
    change_evidence(world, path=path, revision=revision)
    result = build(world)
    assert result.returncode == 1
    assert b'evidence' in result.stderr and b'sentinel' in result.stderr
    assert not (world.root / 'instructions/AGENTS.manifest.json').exists()


@pytest.mark.parametrize('sentinel', ['none recorded', 'n/a'])
@pytest.mark.parametrize('status', ['recorded', 'none recorded', 'n/a'])
def test_paired_evidence_sentinels_preserve_metadata_without_owner_lookup(world, sentinel, status):
    expected = change_evidence(world, owner='notes', path=sentinel, revision=sentinel, status=status)
    result = build(world)
    assert result.returncode == 0, result.stderr
    assert json.loads(outputs(world)[1])['fragments'][0]['evidence'][0] == expected


@pytest.mark.parametrize('owner', ['Bad', 'bad/name', 'lore:notes', ':records'])
def test_evidence_owner_requires_a_project_prefix(world, owner):
    change_evidence(world, owner=owner)
    result = build(world)
    assert result.returncode == 1
    assert b'evidence owner' in result.stderr
    assert b'Traceback' not in result.stderr


@pytest.mark.parametrize('case', ['registered', 'unregistered', 'worktree', 'alien'])
def test_evidence_only_external_owner_uses_registry_and_override_identity(world, case):
    lore_evidence(world)
    external = world.root.parent / 'notes'
    git(world.root.parent, 'clone', '-q', str(world.root), str(external))
    expected = change_evidence(world, owner='notes')
    if case != 'unregistered':
        registry = world.config / 'projects.toml'
        registry.write_text(registry.read_text().replace('[projects]\n', '[projects]\nnotes = ' + json.dumps(str(external)) + '\n', 1))
    args = ()
    if case in ('worktree', 'alien'):
        selected = world.root.parent / 'notes-override'
        if case == 'worktree': git(external, 'worktree', 'add', '-q', '--detach', str(selected), 'HEAD')
        else: git(world.root.parent, 'clone', '-q', str(external), str(selected))
        args = ('--owner-root', f'notes={selected}')
    result = build(world, 'write', *args)
    if case in ('unregistered', 'alien'):
        assert result.returncode == 1
        assert b'registered' in result.stderr and b'notes' in result.stderr
        assert not (world.root / 'instructions/AGENTS.manifest.json').exists()
    else:
        assert result.returncode == 0, result.stderr
        assert json.loads(outputs(world)[1])['fragments'][0]['evidence'][0] == expected
        assert build(world, 'check', *args).returncode == 0


@pytest.mark.parametrize('case', ['registered', 'unregistered', 'missing-path', 'alien'])
def test_records_evidence_owner_reads_the_registered_records_directory(world, case):
    store = world.store
    record = store / 'lore/tasks/lore-000000.md'
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text('Disposable task record.\n')
    git(store, 'add', '.')
    git(store, 'commit', '-q', '-m', 'test: add a task record')
    path = 'tasks/absent.md' if case == 'missing-path' else 'tasks/lore-000000.md'
    expected = change_evidence(world, owner='lore:records', path=path,
                               revision=git(store, 'rev-parse', 'HEAD').decode().strip())
    registry = world.config / 'projects.toml'
    records = ('[records]\n' +
               ('' if case == 'unregistered' else 'lore = ' + json.dumps(str(store / 'lore')) + '\n') +
               'ops = ' + json.dumps(str(store / 'ops')) + '\n')
    registry.write_text(registry.read_text().partition('[records]\n')[0] + records)
    args = ()
    if case == 'alien':
        alien = world.root.parent / 'records-alien'
        git(world.root.parent, 'clone', '-q', str(store), str(alien))
        args = ('--owner-root', f'lore:records={alien / "lore"}')
    result = build(world, 'write', *args)
    if case == 'registered':
        assert result.returncode == 0, result.stderr
        assert json.loads(outputs(world)[1])['fragments'][0]['evidence'][0] == expected
        assert build(world, 'check').returncode == 0
    else:
        assert result.returncode == 1
        assert b'lore:records' in result.stderr and b'Traceback' not in result.stderr
        assert not (world.root / 'instructions/AGENTS.manifest.json').exists()


def inventory(root):
    catalog = tomllib.loads((root / 'instructions/assembly.toml').read_text())
    return ([f['id'] for f in catalog['fragments']],
            {f['classification'] for f in catalog['fragments']})


def test_world_copies_are_independent(world_template, tmp_path, home):
    a = copy_world(world_template, tmp_path / 'a', home)
    b = copy_world(world_template, tmp_path / 'b', home)
    with (a.root / 'instructions/assembly.toml').open('a') as stream:
        stream.write('# changed in a\n')
    git(a.root, 'commit', '-q', '-am', 'test: change one copy')
    catalog = 'instructions/assembly.toml'
    assert (b.root / catalog).read_bytes() == (world_template.root / catalog).read_bytes()
    assert git(b.root, 'rev-parse', 'HEAD') == git(world_template.root, 'rev-parse', 'HEAD')
    assert git(a.root, 'rev-parse', 'HEAD') != git(b.root, 'rev-parse', 'HEAD')


def test_world_copy_registry_names_its_own_directories(world, tmp_path):
    registry = tomllib.loads((world.config / 'projects.toml').read_text())
    assert registry['projects']['ops'] == str(world.ops)
    assert registry['projects']['lore'] == str(tmp_path / 'wrong-lore')
    assert registry['records']['lore'] == str(world.store / 'lore')


def test_world_copy_refuses_a_stale_template_path(world_template, tmp_path, home):
    private = copy_world(world_template, tmp_path / 'p', home)
    (private.root / 'stale.txt').write_text(str(tmp_path / 'p') + '\n')
    with pytest.raises(AssertionError, match='stale.txt'):
        copy_world(private, tmp_path / 'q', home)


def test_catalog_inventory_preserves_v1_mandatory_ids():
    catalog = tomllib.loads((ROOT / 'instructions/assembly.toml').read_text())
    classes = {f['id']: f['classification'] for f in catalog['fragments']}
    assert list(classes) == CATALOG_IDS
    assert classes == {name: 'adaptable' if name in ADAPTABLE_IDS else 'mandatory'
                       for name in CATALOG_IDS}


def test_historical_reference_fixtures_match_independent_git_blobs():
    for name, object_id, expected in [
        ('baseline.md', '5297be329c58bc758b20c48a504a87887be5470a', '66f5ae3d32e218ac3688969171179501ecdcc253e4d9a01f48c05ddb04350642'),
        ('initial.md', '08bd5862dcd0fa47000dac7f13e8617875f99586', '2729ca9ae116c50501a65764af73b4729498df283407f8b6a5a5e98e15cc2760')]:
        fixture = (ROOT / 'tools/fixtures/instruction-assembly' / name).read_bytes()
        assert fixture == git(ROOT, 'cat-file', 'blob', object_id)
        assert hashlib.sha256(fixture).hexdigest() == expected


def test_fixture_subprocesses_receive_no_inherited_environment(world, tmp_path, monkeypatch):
    monkeypatch.setenv('LORE_TEST_CANARY', 'fake-credential')
    assert set(world.env) == {'PATH', 'HOME', *HERMETIC_GIT, 'XDG_CONFIG_HOME', 'LORE_FIXTURE_RESOLVER'}
    assert world.env['HOME'] == str(tmp_path / 'home')
    shown = git(world.root, '-c', 'alias.show-env=!env', 'show-env').decode()
    assert 'LORE_TEST_CANARY' not in shown
    assert f'HOME={tmp_path / "home"}\n' in shown


def test_render_reproduces_initial_bytes_without_writing(world):
    result = build(world, 'render')
    assert result.returncode == 0, result.stderr
    assert result.stdout == world.initial
    assert not (world.root / 'instructions/AGENTS.manifest.json').exists()


def files(root):
    return {path: path.read_bytes() for path in sorted(root.rglob('*')) if path.is_file()}


def test_render_manifest_previews_the_pair_write_produces_without_writing(world):
    before = files(world.root.parent)
    plain, preview = build(world, 'render'), build(world, 'render', '--manifest')
    assert files(world.root.parent) == before
    assert plain.returncode == 0 and preview.returncode == 0, preview.stderr
    assert json.loads(preview.stdout)['artifact']['sha256'] == hashlib.sha256(plain.stdout).hexdigest()
    assert build(world).returncode == 0
    assert outputs(world) == (plain.stdout, preview.stdout)


def test_render_reads_the_resolver_and_writes_nothing(world):
    add_projects(world)
    projects = world_block(read_rows(world))
    before = files(world.root.parent)
    plain, preview = invoke(world, 'render'), invoke(world, 'render', '--manifest')
    assert files(world.root.parent) == before
    assert plain.returncode == 0 and preview.returncode == 0, preview.stderr
    assert plain.stderr == preview.stderr == b''
    assert plain.stdout.endswith(projects)
    assert b'zz00' in projects and b'secret' not in plain.stdout
    assert invoke(world, 'write').returncode == 0
    assert outputs(world) == (plain.stdout, preview.stdout)


def test_write_generates_the_projects_fragment_from_the_resolver(world):
    add_projects(world)
    assert build(world).returncode == 0
    fragment = (world.root / 'instructions/fragments/projects.md').read_bytes()
    assert fragment == world_block(read_rows(world))
    text = fragment.decode()
    assert '- `mind6` — mindful v6 (mindful) — Thought store' in text
    assert 'Retired: `mind3` (mindful v3, 2026-10-04) → `mind6`.' in text
    assert '- `ops` — Shared tooling in bin/.' in text.partition('### Feedback owners')[2]
    assert '`secret`' not in text and 'Secret work tooling' not in text and '`oldwork`' not in text
    manifest = json.loads(outputs(world)[1])
    record = next(f for f in manifest['fragments'] if f['id'] == 'projects')
    assert record['generated'] == 'tasks-resolve' and record['owner'] == 'lore' and record['rules'] == []
    assert build(world, 'check').returncode == 0


@pytest.mark.parametrize('args', [(), ('--manifest',)])
def test_render_with_a_missing_source_prints_nothing(world, args):
    (world.root / 'instructions/fragments/core.md').unlink()
    result = build(world, 'render', *args)
    assert result.returncode == 1
    assert b'instructions/fragments/core.md' in result.stderr
    assert not result.stdout


def test_write_reproducible_manifest_spans_and_no_rewrite(world):
    assert build(world).returncode == 0
    before = outputs(world)
    manifest = json.loads(before[1])
    assert before[0] == world.initial
    assert len(before[0]) == sum(f['length'] for f in manifest['fragments']) + 13
    for f in manifest['fragments']:
        owner = world.root if f['owner'] == 'lore' else world.ops
        data = (owner / f['source']).read_bytes()
        if f['owner'] == 'lore': data = load_assembler(world).scan_rules(data)['rendered']
        assert before[0][f['offset']:f['offset'] + f['length']] == data
    stamps = [(world.root / p).stat().st_mtime_ns for p in
              ('instructions/AGENTS.md', 'instructions/AGENTS.manifest.json')]
    git(world.root, 'add', '.')
    git(world.root, 'commit', '-q', '-m', 'test: commit generated pair')
    assert build(world).returncode == 0
    assert outputs(world) == before
    assert stamps == [(world.root / p).stat().st_mtime_ns for p in
                      ('instructions/AGENTS.md', 'instructions/AGENTS.manifest.json')]
    assert build(world, 'check').returncode == 0


@pytest.mark.parametrize('change', ['duplicate', 'version', 'unknown', 'empty-evidence', 'traversal', 'eof', 'missing'])
def test_bad_inputs_do_not_modify_outputs(world, change):
    assert build(world).returncode == 0
    before = outputs(world)
    path = world.root / 'instructions/assembly.toml'
    text = path.read_text()
    if change == 'duplicate': text = text.replace('id = "refactoring"', 'id = "core"', 1)
    elif change == 'version': text = text.replace('version = 1', 'version = 2', 1)
    elif change == 'unknown': text = text.replace('version = 1', 'version = 1\nmisspelled = "value"', 1)
    elif change == 'empty-evidence': text = text.replace('status = "none recorded"', 'status = ""', 1)
    elif change == 'traversal': text = text.replace('instructions/fragments/core.md', '../outside.md', 1)
    elif change == 'eof':
        source = world.root / 'instructions/fragments/core.md'
        source.write_bytes(source.read_bytes() + b'\n')
    else: (world.root / 'instructions/fragments/core.md').unlink()
    path.write_text(text)
    result = build(world)
    assert result.returncode == 1
    assert outputs(world) == before


@pytest.mark.parametrize('change', ['remove', 'downgrade'])
@pytest.mark.parametrize('command', ['render', 'write', 'check'])
def test_committed_mandatory_minimum_survives_proposed_catalog_and_manifest(world, change, command):
    assert build(world).returncode == 0
    git(world.root, 'add', '.')
    git(world.root, 'commit', '-q', '-m', 'test: record mandatory minimum')
    catalog = world.root / 'instructions/assembly.toml'
    text = catalog.read_text()
    if change == 'remove':
        begin = text.index('[[fragments]]')
        end = text.index('[[fragments]]', begin + 1)
        text = text[:begin] + text[end:]
    else: text = text.replace('classification = "mandatory"', 'classification = "adaptable"', 1)
    catalog.write_text(text)
    manifest = world.root / 'instructions/AGENTS.manifest.json'
    proposed = json.loads(manifest.read_text())
    proposed['fragments'] = [f for f in proposed['fragments'] if f['id'] != 'core']
    manifest.write_text(json.dumps(proposed))
    before = outputs(world)
    result = build(world, command)
    assert result.returncode == 1
    assert b'mandatory' in result.stderr
    assert outputs(world) == before


@pytest.mark.parametrize('path', ['instructions/AGENTS.md', 'instructions/AGENTS.manifest.json'])
def test_output_symlink_is_refused_before_either_file_changes(world, path):
    assert build(world).returncode == 0
    output = world.root / path
    saved = output.read_bytes()
    external = world.root.parent / 'outside-output'
    external.write_bytes(saved)
    output.unlink()
    output.symlink_to(external)
    result = build(world)
    assert result.returncode == 1 and b'symlink' in result.stderr
    assert external.read_bytes() == saved


def test_source_symlink_cannot_escape_owner(world):
    path = world.root / 'instructions/fragments/core.md'
    external = world.root.parent / 'outside-core'
    external.write_bytes(path.read_bytes())
    path.unlink()
    path.symlink_to(external)
    result = build(world)
    assert result.returncode == 1 and b'owner' in result.stderr
    assert not (world.root / 'instructions/AGENTS.manifest.json').exists()


@pytest.mark.parametrize('kind', ['unborn', 'not-git'])
def test_failed_git_is_not_bootstrap(world, kind):
    shutil.rmtree(world.root / '.git')
    if kind == 'unborn': git(world.root, 'init', '-q')
    result = build(world, 'render')
    assert result.returncode == 1 and b'git' in result.stderr.lower()


@pytest.mark.parametrize('command', ['write', 'check'])
def test_override_requires_registered_records_repository(world, command):
    alien = world.root.parent / 'alien'
    git(world.root.parent, 'clone', '-q', str(world.store), str(alien))
    result = invoke(world, command, '--owner-root', f'ops:records={alien / "ops"}')
    assert result.returncode == 1 and b'registered ops:records' in result.stderr


def test_records_worktree_override_is_announced_and_valid(world):
    worktree = world.root.parent / 'records-worktree'
    git(world.store, 'worktree', 'add', '-q', '--detach', str(worktree), 'HEAD')
    result = invoke(world, 'write', '--owner-root', f'ops:records={worktree / "ops"}')
    assert result.returncode == 0, result.stderr
    result = invoke(world, 'check', '--owner-root', f'ops:records={worktree / "ops"}')
    assert result.returncode == 0
    assert result.stderr.count(b'owner-root override') == 1
    assert str(worktree).encode() in result.stderr


def test_explicit_evidence_sentinels_are_preserved(world):
    assert build(world).returncode == 0
    evidence = [e for f in json.loads(outputs(world)[1])['fragments'] for e in f['evidence']]
    assert {'none recorded', 'n/a'} <= {e['status'] for e in evidence}


@pytest.mark.parametrize('bad', [{'version': 1, 'fragments': []}, {'version': True, 'fragments': []}])
def test_malformed_committed_manifest_does_not_override_catalog_minimum(world, bad):
    (world.root / 'instructions/AGENTS.manifest.json').write_text(json.dumps(bad))
    git(world.root, 'add', '.')
    git(world.root, 'commit', '-q', '-m', 'test: corrupt committed manifest')
    result = build(world, 'render')
    assert result.returncode == 0
    assert build(world, 'check').returncode == 1


def load_assembler(world):
    loader = importlib.machinery.SourceFileLoader('tested_assembly', str(world.root / 'bin/assemble-instructions'))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    # No bytecode beside the world's assembler: copy_world would reject the pyc.
    previous, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def test_loading_the_assembler_writes_no_bytecode_beside_it(tmp_path, monkeypatch):
    # A pyc beside a world's assembler names its template, which copy_world rejects; a
    # host that sets PYTHONPYCACHEPREFIX hides this, so pin the hosted runner's default.
    (tmp_path / 'bin').mkdir()
    shutil.copy(ROOT / 'bin/assemble-instructions', tmp_path / 'bin/assemble-instructions')
    monkeypatch.setattr(sys, 'pycache_prefix', None)
    monkeypatch.setattr(sys, 'dont_write_bytecode', False)
    load_assembler(SimpleNamespace(root=tmp_path))
    assert not (tmp_path / 'bin/__pycache__').exists()


def test_interrupted_pair_is_detected_and_repaired(world, monkeypatch):
    assert build(world).returncode == 0
    module = load_assembler(world)
    core = world.root / 'instructions/fragments/core.md'
    core.write_bytes(core.read_bytes() + b'- Additional approved policy.\n')
    add_last_fixture_rule(world, core)
    catalog_bytes = (world.root / 'instructions/assembly.toml').read_bytes()
    catalog = tomllib.loads(catalog_bytes.decode())
    sources = {f['id']: ((world.root if f['owner'] == 'lore' else world.ops) / f['source']).read_bytes()
               for f in catalog['fragments']}
    artifact, manifest = module.assemble(catalog_bytes, sources,
                                        (world.root / 'bin/assemble-instructions').read_bytes(), set(), rule_records=module.read_rule_set(world.root), exclusions={})
    replace = module.os.replace
    count = 0
    def stop_after_artifact(src, dst):
        nonlocal count
        count += 1
        if count == 2: raise OSError('interrupted pair')
        replace(src, dst)
    with monkeypatch.context() as patch:
        patch.setattr(module.os, 'replace', stop_after_artifact)
        with pytest.raises(OSError, match='interrupted pair'):
            module.write_outputs(world.root, artifact, manifest, {})
    assert build(world, 'check').returncode == 1
    assert not list((world.root / 'instructions').glob('.AGENTS*'))
    assert build(world).returncode == 0
    assert build(world, 'check').returncode == 0


def test_blob_ids_match_git_without_a_subprocess(world, monkeypatch):
    module = load_assembler(world)
    catalog = tomllib.loads((world.root / 'instructions/assembly.toml').read_text())
    inputs = [((world.root if f['owner'] == 'lore' else world.ops) / f['source']).read_bytes()
              for f in catalog['fragments']]
    current = tomllib.loads((ROOT / 'instructions/assembly.toml').read_text())
    inputs += [(ROOT / f['source']).read_bytes() for f in current['fragments'] if f['owner'] == 'lore']
    inputs.append((ROOT / 'bin/assemble-instructions').read_bytes())
    expected = [subprocess.run(['git', '-C', str(world.root), 'hash-object', '--stdin'], input=data,
                               capture_output=True, check=True).stdout.decode().strip() for data in inputs]
    def refuse(*args, **kwargs):
        raise AssertionError('blob must not start a subprocess')
    monkeypatch.setattr(module.subprocess, 'run', refuse)
    assert [module.blob(data) for data in inputs] == expected


def test_foreign_git_calls_ask_for_local_env_names_once(world, monkeypatch):
    module = load_assembler(world)
    calls = []
    run = module.subprocess.run
    def counting(argv, *args, **kwargs):
        calls.append(argv)
        return run(argv, *args, **kwargs)
    monkeypatch.setattr(module.subprocess, 'run', counting)
    heads = {module.git_bytes(world.ops, 'rev-parse', 'HEAD') for _ in range(3)}
    assert len(heads) == 1
    assert sum('--local-env-vars' in argv for argv in calls) == 1


def evidence_catalog(*pointers):
    return {'fragments': [{'evidence': [{'owner': owner, 'revision': revision, 'path': path}
                                        for owner, revision, path in pointers]}]}


def commit_files(world, files):
    for name, data in files.items():
        (world.root / name).write_bytes(data)
    git(world.root, 'add', '--', *files)
    git(world.root, 'commit', '-q', '-m', 'test: historical evidence files')
    return git(world.root, 'rev-parse', 'HEAD').decode().strip()


def invalid(module, catalog, owners):
    with pytest.raises(ValueError) as error:
        module.validate_evidence(catalog, owners)
    return str(error.value)


def test_newline_paths_keep_their_answers_paired(world):
    module = load_assembler(world)
    head = commit_files(world, {'notes\nwith newline.md': b'kept\n', 'binary.dat': b'a\0b\0\0c\n',
                                'plain.md': b'plain\n'})
    owners = {'lore': world.root}
    module.validate_evidence(evidence_catalog(('lore', head, 'notes\nwith newline.md'),
                                              ('lore', head, 'binary.dat'), ('lore', head, 'plain.md')), owners)
    assert invalid(module, evidence_catalog(('lore', head, 'notes\nwith newline.md'), ('lore', head, 'binary.dat'),
                                            ('lore', head, 'docs')),
                   owners) == f'invalid evidence lore {head}:docs: historical path must identify a file blob'


def test_batch_call_failure_is_a_git_failure(world, monkeypatch):
    module = load_assembler(world)
    head = commit_files(world, {'plain.md': b'plain\n'})
    def old_git(argv, *args, **kwargs):
        return subprocess.CompletedProcess(argv, 129, b'', b"error: unknown switch `Z'")
    monkeypatch.setattr(module.subprocess, 'run', old_git)
    assert invalid(module, evidence_catalog(('lore', head, 'plain.md')),
                   {'lore': world.root}) == f"invalid evidence lore {head}:plain.md: git failed: error: unknown switch `Z'"


def test_missing_paths_are_not_file_blobs(world):
    module = load_assembler(world)
    head = commit_files(world, {'plain.md': b'plain\n'})
    assert invalid(module, evidence_catalog(('lore', head, 'notes\nmissing.md'), ('lore', head, 'plain.md')),
                   {'lore': world.root}) == f'invalid evidence lore {head}:notes\nmissing.md: historical path must identify a file blob'


def test_first_failing_pointer_in_catalog_order_is_reported(world):
    module = load_assembler(world)
    head = commit_files(world, {'plain.md': b'plain\n'})
    ops_head = git(world.ops, 'rev-parse', 'HEAD').decode().strip()
    owners = {'lore': world.root, 'ops': world.ops}
    assert invalid(module, evidence_catalog(('lore', head, 'plain.md'), ('ops', ops_head, 'missing.md'),
                                            ('lore', 'HEAD', 'plain.md')),
                   owners) == f'invalid evidence ops {ops_head}:missing.md: historical path must identify a file blob'
    assert invalid(module, evidence_catalog(('lore', 'HEAD', 'plain.md'), ('ops', ops_head, 'missing.md')),
                   owners) == 'invalid evidence lore HEAD:plain.md: revision must be a full immutable commit id'


def test_earlier_invalid_pointer_outranks_a_later_repository_failure(world):
    module = load_assembler(world)
    head = commit_files(world, {'plain.md': b'plain\n'})
    owners = {'lore': world.root, 'ops': world.root.parent / 'no-such-ops'}
    unavailable = ('ops', '0' * 40, 'docs/notes.md')
    assert invalid(module, evidence_catalog(('lore', head, 'missing.md'), unavailable),
                   owners) == f'invalid evidence lore {head}:missing.md: historical path must identify a file blob'
    assert invalid(module, evidence_catalog(unavailable, ('lore', head, 'missing.md')),
                   owners).startswith(f'invalid evidence ops {"0" * 40}:docs/notes.md: git failed: ')


def test_unreadable_historical_blob_is_rejected(world):
    module = load_assembler(world)
    head = commit_files(world, {'damaged.md': b'content that will not survive truncation\n', 'plain.md': b'plain\n'})
    object_id = git(world.root, 'rev-parse', f'{head}:damaged.md').decode().strip()
    loose = world.root / '.git/objects' / object_id[:2] / object_id[2:]
    loose.chmod(0o644)
    loose.write_bytes(loose.read_bytes()[:12])
    message = invalid(module, evidence_catalog(('lore', head, 'plain.md'), ('lore', head, 'damaged.md'),
                                               ('lore', head, 'plain.md')), {'lore': world.root})
    assert message.startswith(f'invalid evidence lore {head}:damaged.md: historical blob is unreadable: ')


def test_evidence_validation_spawns_one_git_per_owner(world, monkeypatch):
    module = load_assembler(world)
    catalog = module.catalog_from((world.root / 'instructions/assembly.toml').read_bytes())
    owners = {'lore': world.root, 'ops': world.ops,
              'lore:records': world.store / 'lore', 'ops:records': world.store / 'ops'}
    concrete = {e['owner'] for f in catalog['fragments'] for e in f['evidence']
                if e['path'] not in ('none recorded', 'n/a')}
    calls = []
    run = module.subprocess.run
    def counting(argv, *args, **kwargs):
        calls.append(argv)
        return run(argv, *args, **kwargs)
    monkeypatch.setattr(module.subprocess, 'run', counting)
    module.validate_evidence(catalog, owners)
    lookups = [argv for argv in calls if '--local-env-vars' in argv]
    assert len(calls) - len(lookups) <= len(concrete)
    assert len(lookups) <= 1


def commit_pair(world):
    assert build(world).returncode == 0
    git(world.root, 'add', '.')
    git(world.root, 'commit', '-q', '-m', 'test: commit assembled pair')


@pytest.mark.parametrize('path', ['instructions/assembly.toml', 'instructions/fragments/core.md',
                                  'instructions/AGENTS.md', 'instructions/AGENTS.manifest.json'])
def test_invalid_staged_input_cannot_be_hidden_by_restoring_disk(world, path):
    commit_pair(world)
    file = world.root / path
    before = file.read_bytes()
    file.write_bytes(b'invalid staged bytes\n')
    git(world.root, 'add', path)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(before)
    assert build(world, 'check').returncode == 1


def test_consistent_index_ignores_unstaged_policy_but_working_tree_check_rejects_it(world):
    commit_pair(world)
    source = world.root / 'instructions/fragments/core.md'
    source.write_bytes(source.read_bytes() + b'- Approved policy update.\n')
    add_last_fixture_rule(world, source)
    assert build(world).returncode == 0
    git(world.root, 'add', '.')
    source.write_bytes(source.read_bytes() + b'- Unstaged policy.\n')
    assert build(world, 'check').returncode == 0
    assert build(world, 'check', '--working-tree').returncode == 1


def test_staged_invalid_evidence_cannot_be_hidden_by_a_valid_disk_catalog(world):
    commit_pair(world)
    catalog = world.root / 'instructions/assembly.toml'
    valid = catalog.read_bytes()
    change_evidence(world, revision='0' * 40)
    git(world.root, 'add', 'instructions/assembly.toml')
    catalog.write_bytes(valid)
    result = build(world, 'check')
    assert result.returncode == 1
    assert b'evidence' in result.stderr and b'0' * 40 in result.stderr
    assert build(world, 'check', '--working-tree').returncode == 0


def test_staged_valid_evidence_ignores_an_invalid_disk_catalog(world):
    commit_pair(world)
    change_evidence(world, location='Another inspected section')
    assert build(world).returncode == 0
    git(world.root, 'add', '.')
    change_evidence(world, revision='0' * 40)
    assert build(world, 'check').returncode == 0
    result = build(world, 'check', '--working-tree')
    assert result.returncode == 1 and b'evidence' in result.stderr


def test_worktree_commit_hook_uses_each_evidence_owners_repository(world):
    commit_pair(world)
    add_projects(world)
    worktree = world.root.parent / 'lore-worktree'
    git(world.root, 'worktree', 'add', '-q', '-b', 'hook-evidence', str(worktree), 'HEAD')
    hooks = worktree / 'fixture-no-hooks'
    hooks.mkdir()
    hook = hooks / 'pre-commit'
    hook.write_text('#!/bin/sh\nexec ' + sys.executable + ' bin/assemble-instructions check\n')
    hook.chmod(0o755)
    (worktree / 'other.md').write_text('Unrelated staged content.\n')
    git(worktree, 'add', 'other.md')
    result = subprocess.run(['git', '-C', str(worktree), 'commit', '-q', '-m', 'test: hook evidence'],
                            env=world.env, capture_output=True)
    assert result.returncode == 0, result.stderr


def test_default_check_skips_resolver_drift_with_a_clean_index(world):
    commit_pair(world)
    add_projects(world)
    result = build(world, 'check')
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize('path', ['instructions/assembly.toml', 'instructions/fragments/projects.md'])
def test_staged_assembly_inputs_require_current_projects_render(world, path):
    commit_pair(world)
    source = world.root / path
    if path.endswith('.toml'):
        source.write_bytes(source.read_bytes() + b'\n# Stage a catalog change.\n')
    else:
        source.write_bytes(source.read_bytes().replace(b'Shared tooling', b'Common tooling', 1))
    git(world.root, 'add', path)
    add_projects(world)
    result = build(world, 'check')
    assert result.returncode == 1
    assert b'instructions/fragments/projects.md differs from tasks resolve' in result.stderr


def test_hook_environment_preserves_the_selected_local_index(world):
    commit_pair(world)
    catalog = world.root / 'instructions/assembly.toml'
    valid = catalog.read_bytes()
    alternate = world.root.parent / 'hook-index'
    shutil.copy(world.root / '.git/index', alternate)
    world.env.update(GIT_DIR=str(world.root / '.git'), GIT_WORK_TREE=str(world.root), GIT_INDEX_FILE=str(alternate))
    change_evidence(world, revision='0' * 40)
    subprocess.run(['git', '-C', str(world.root), 'add', 'instructions/assembly.toml'],
                   env=world.env, check=True, capture_output=True)
    catalog.write_bytes(valid)
    result = build(world, 'check')
    assert result.returncode == 1
    assert b'0' * 40 in result.stderr


REQUIRED_PATHS = ['instructions/assembly.toml', 'instructions/AGENTS.md',
                  'instructions/AGENTS.manifest.json', 'bin/assemble-instructions'] + [
                      f'instructions/fragments/{name}.md' for name in IDS[:-1]]

@pytest.mark.parametrize('action', ['delete', 'rename'])
@pytest.mark.parametrize('path', REQUIRED_PATHS)
def test_required_staged_delete_or_rename_never_falls_back_to_disk(world, action, path):
    commit_pair(world)
    file = world.root / path
    before = file.read_bytes()
    if action == 'delete': git(world.root, 'rm', '-q', path)
    else: git(world.root, 'mv', path, path + '.moved')
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(before)
    assert build(world, 'check').returncode == 1


def test_staged_assembler_must_equal_executing_code(world):
    commit_pair(world)
    script = world.root / 'bin/assemble-instructions'
    script.write_bytes(script.read_bytes() + b'\n# stage intended code\n')
    assert build(world).returncode == 0
    git(world.root, 'add', '.')
    script.write_bytes(script.read_bytes() + b'\n# different executing code\n')
    result = build(world, 'check')
    assert result.returncode == 1
    assert b'assembler' in result.stderr and b'index' in result.stderr


def test_unrelated_staging_keeps_working_tree_check(world):
    commit_pair(world)
    (world.root / 'other.md').write_text('unrelated\n')
    git(world.root, 'add', 'other.md')
    (world.root / 'instructions/AGENTS.md').write_text('unstaged drift\n')
    assert build(world, 'check').returncode == 1


def test_resolver_drift_and_failure_are_reported_and_skip_is_narrow(world):
    commit_pair(world)
    add_projects(world)
    assert build(world, 'check', '--working-tree').returncode == 1
    assert build(world, 'check', '--working-tree', '--skip-projects-render').returncode == 0
    (world.root / 'instructions/AGENTS.md').write_text('stale artifact\n')
    assert build(world, 'check', '--working-tree', '--skip-projects-render').returncode == 1
    (world.config.parent / 'resolver.json').write_text('{}')
    result = build(world, 'check', '--working-tree')
    assert result.returncode == 1 and b'rendering from tasks resolve failed' in result.stderr
    assert b'unexpected tasks query' in result.stderr and b'Traceback' not in result.stderr


def test_entry_without_identity_renders_a_placeholder_naming_the_repair(world):
    rows = read_rows(world)
    del rows[2]['entry']['name'], rows[2]['entry']['purpose']
    del rows[3]['entry']['name'], rows[3]['entry']['purpose']
    write_resolver(world.root.parent, rows)
    assert build(world).returncode == 0
    text = (world.root / 'instructions/fragments/projects.md').read_text()
    assert ('- `mind6` — (no identity recorded — run `tasks identity refresh mind6`, or seed it with'
            ' `tasks identity refresh mind6 --from <file>`)') in text
    assert 'Retired: `mind3` (no identity recorded, 2026-10-04) → `mind6`.' in text
    assert build(world, 'check').returncode == 0


@pytest.mark.parametrize('damage', ['identity', 'warning', 'unknown-profile'])
def test_resolver_entries_that_cannot_render_fail_with_the_repair(world, damage):
    rows = read_rows(world)
    if damage == 'identity': rows[2]['entry']['purpose'] = ''
    elif damage == 'unknown-profile': rows[2]['entry']['profile'] = 'nonesuch'
    write_resolver(world.root.parent, rows)
    if damage == 'warning':
        path = world.config.parent / 'resolver.json'
        replies = json.loads(path.read_text())
        replies['resolve --all --json']['warnings'] = ['mind6: cannot read its config']
        path.write_text(json.dumps(replies))
    result = build(world)
    assert result.returncode == 1 and b'Traceback' not in result.stderr
    assert {'identity': b'mind6: records entry has an invalid identity purpose', 'warning': b'cannot read its config',
            'unknown-profile': b'unknown or invalid profile'}[damage] in result.stderr
    assert not (world.root / 'instructions/AGENTS.manifest.json').exists()


def test_private_profile_by_path_rule_leaves_the_global_block(world):
    rows = read_rows(world)
    hidden = world.root.parent / 'work-tree'
    rows.append(resolver_row(world.root.parent, 'pathwork', checkout=hidden / 'pathwork', name='pathwork', purpose='By path'))
    del rows[-1]['entry']['profile']
    write_resolver(world.root.parent, rows)
    (world.store / 'lore/profiles.toml').write_text(f'[[family]]\npath = {json.dumps(str(hidden))}\nprofiles = ["work"]\n')
    result = invoke(world, 'render')
    assert result.returncode == 0, result.stderr
    assert b'pathwork' not in result.stdout and b'`mind6`' in result.stdout


END_MARKER = b'<!-- ops:projects end -->\n'


def add_projects(world, count=1):
    """Register `count` new projects with the world's resolver, as a host registration would."""
    rows = read_rows(world)
    rows += [resolver_row(world.root.parent, 'zz%02d' % n, name='fixture %02d' % n, purpose='A newly registered project')
             for n in range(count)]
    write_resolver(world.root.parent, rows)


def refresh_projects(world, count=1):
    """Register new projects and regenerate the Projects fragment without reassembling."""
    add_projects(world, count)
    (world.root / 'instructions/fragments/projects.md').write_bytes(world_block(read_rows(world)))


def snapshot(world):
    return outputs(world) + ((world.root / 'instructions/fragments/projects.md').read_bytes(),)


def check_without_writes(world, *args):
    before = snapshot(world)
    result = build(world, 'check', *args)
    assert snapshot(world) == before
    assert result.returncode == 1
    assert b'Traceback' not in result.stderr
    return result.stderr.decode()


def test_resolver_drift_names_the_fragment_and_the_repair(world):
    commit_pair(world)
    add_projects(world)
    err = check_without_writes(world, '--working-tree')
    assert 'instructions/fragments/projects.md differs from tasks resolve' in err
    assert 'run just assemble in lore' in err
    assert 'just projects' not in err
    assert '+ - `zz00` — fixture 00' in err


def test_refreshed_projects_input_with_stale_artifact_is_projects_only(world):
    commit_pair(world)
    refresh_projects(world)
    err = check_without_writes(world)
    assert 'artifact Projects block stale' in err
    assert 'just assemble in lore' in err
    assert 'just projects' not in err and 'instructions/fragments/' not in err
    assert '+ - `zz00` — fixture 00' in err


def test_projects_evidence_is_bounded(world):
    commit_pair(world)
    refresh_projects(world, 40)
    err = check_without_writes(world)
    changed = [line for line in err.splitlines() if line.lstrip().startswith(('+ ', '- '))]
    assert 0 < len(changed) < 40
    assert 'more changed lines' in err


@pytest.mark.parametrize('drift', ['local', 'mixed'])
def test_local_or_mixed_artifact_drift_keeps_the_fragment_hint(world, drift):
    commit_pair(world)
    core = world.root / 'instructions/fragments/core.md'
    core.write_bytes(core.read_bytes() + b'- Unassembled policy.\n')
    add_last_fixture_rule(world, core)
    if drift == 'mixed': refresh_projects(world)
    err = check_without_writes(world)
    assert 'artifact stale; edit instructions/fragments/' in err
    assert 'Projects block' not in err


@pytest.mark.parametrize('damage', ['missing', 'duplicated'])
def test_unrecognised_markers_keep_the_general_failure(world, damage):
    commit_pair(world)
    refresh_projects(world)
    artifact = world.root / 'instructions/AGENTS.md'
    data = artifact.read_bytes()
    artifact.write_bytes(data.replace(END_MARKER, b'') if damage == 'missing' else data + END_MARKER)
    err = check_without_writes(world)
    assert 'artifact stale; edit instructions/fragments/' in err
    assert 'Projects block' not in err


def test_projects_only_classification_reads_the_staged_artifact(world):
    commit_pair(world)
    core = world.root / 'instructions/fragments/core.md'
    core.write_bytes(core.read_bytes() + b'- Approved policy update.\n')
    add_last_fixture_rule(world, core)
    assert build(world).returncode == 0
    git(world.root, 'add', '.')
    add_projects(world)
    assert build(world).returncode == 0
    err = check_without_writes(world)
    assert 'instructions/fragments/projects.md differs from tasks resolve' in err
    assert build(world, 'check', '--working-tree').returncode == 0
    git(world.root, 'add', 'instructions/fragments/projects.md')
    err = check_without_writes(world)
    assert 'artifact Projects block stale' in err


def test_unrelated_staging_classifies_the_working_tree_artifact(world):
    commit_pair(world)
    (world.root / 'other.md').write_text('unrelated\n')
    git(world.root, 'add', 'other.md')
    refresh_projects(world)
    err = check_without_writes(world)
    assert 'artifact Projects block stale' in err
    assert build(world).returncode == 0
    assert build(world, 'check').returncode == 0


def test_pinned_proofs_survive_current_policy_renderer_and_internal_api_change(world):
    lore_rev = historical_pair(world)
    ops_rev = git(world.ops, 'rev-parse', 'HEAD').decode().strip()
    args = ('--revision', lore_rev, '--owner-root', f'ops={world.ops}')
    baseline = invoke(world, 'verify-baseline', *args)
    assert baseline.returncode == 0, baseline.stderr
    initial = invoke(world, 'verify-initial', *args, '--projects-revision', ops_rev)
    assert initial.returncode == 0, initial.stderr
    core = world.root / 'instructions/fragments/core.md'
    core.write_bytes(core.read_bytes() + b'- Later approved policy.\n')
    add_last_fixture_rule(world, core)
    assert build(world).returncode == 0
    assert build(world, 'check').returncode == 0
    script = world.root / 'bin/assemble-instructions'
    changed = script.read_text().replace('def assemble(catalog_bytes, sources, assembler_bytes, required_ids, *, mode=',
                                         'def renamed_current_assemble(catalog_bytes, sources, assembler_bytes, required_ids, *, mode=')
    changed = changed.replace('        catalog = catalog_from(catalog_bytes)\n',
                              '        raise ValueError("current production validation must not run")\n')
    script.write_text(changed)
    change_evidence(world, revision='0' * 40)
    (world.root / 'tools/instruction-assembly-proof-driver.py').write_text('raise RuntimeError("current driver must not run")\n')
    (world.config.parent / 'resolver.json').write_text('{}')  # the live resolver must not be read
    assert invoke(world, 'verify-baseline', *args).returncode == 0
    assert invoke(world, 'verify-initial', *args, '--projects-revision', ops_rev).returncode == 0


def test_pinned_proof_rejects_changed_snapshot_and_missing_revision(world):
    historical_pair(world)
    core = world.root / 'instructions/fragments/core.md'
    core.write_bytes(core.read_bytes() + b'- Incorrect initial snapshot.\n')
    changed = historical_pair(world)
    result = invoke(world, 'verify-baseline', '--revision', changed, '--owner-root', f'ops={world.ops}')
    assert result.returncode == 1 and b'baseline' in result.stderr
    result = invoke(world, 'verify-baseline', '--revision', 'missing-revision', '--owner-root', f'ops={world.ops}')
    assert result.returncode == 1 and b'git' in result.stderr.lower()


@pytest.mark.parametrize('change', ['missing', 'unregistered', 'bad-path', 'bad-records'])
def test_registry_errors_are_clear_validation_failures(world, change):
    registry = world.config / 'projects.toml'
    if change == 'missing': registry.unlink()
    elif change == 'unregistered': registry.write_text('[projects]\n')
    elif change == 'bad-records': registry.write_text('records = 1\n' + registry.read_text().partition('[records]\n')[0])
    else: registry.write_text('[projects]\nops = 123\n')
    result = build(world)
    assert result.returncode == 1
    assert b'Traceback' not in result.stderr
    assert not (world.root / 'instructions/AGENTS.manifest.json').exists()


@pytest.mark.parametrize('change', ['missing', 'old-marker', 'duplicate-marker'])
@pytest.mark.parametrize('skip', [False, True])
def test_projects_fragment_structure_and_resolver_failures_are_guarded(world, change, skip):
    commit_pair(world)
    projects = world.root / 'instructions/fragments/projects.md'
    env = world.env
    if change == 'missing':
        if skip: projects.unlink()
        else:
            # Only the fixture tasks and the interpreter are reachable, so no host tasks answers.
            bare = world.root.parent / 'bare-bin'; bare.mkdir()
            (bare / 'git').symlink_to(shutil.which('git'))
            env = {**world.env, 'PATH': str(bare)}
    elif change == 'old-marker': projects.write_bytes(projects.read_bytes().replace(_projects.START.encode(), b'<!-- ops:projects start -->'))
    else: projects.write_bytes(projects.read_bytes() + b'<!-- ops:projects end -->\n')
    args = ['check', '--working-tree', *(['--skip-projects-render'] if skip else [])]
    result = subprocess.run([sys.executable, str(world.root / 'bin/assemble-instructions'), *args],
                            cwd=world.root, env=env, capture_output=True)
    assert result.returncode == 1 and b'Traceback' not in result.stderr
    expected = {('missing', False): b'rendering from tasks resolve failed',
                ('missing', True): b'instructions/fragments/projects.md'}.get(
        (change, skip), b'Projects fragment requires exactly the current marked block')
    assert expected in result.stderr, result.stderr


def test_deployed_recipes_ignore_stale_preparation_environment(world):
    shutil.copy(ROOT / 'justfile', world.root / 'justfile')
    shutil.copy(ROOT / 'bin/skill-sizes.py', world.root / 'bin/skill-sizes.py')
    (world.root / 'hooks').mkdir(exist_ok=True)
    shutil.copy(ROOT / 'hooks/claude-profile', world.root / 'hooks/claude-profile')  # check_cmd compiles it
    for name in ('ops-check', 'ops-docs'):
        (world.root / 'tools' / name).write_text('import sys\n')
    (world.root / 'tools/tt').write_text('import subprocess, sys\nsys.exit(subprocess.run(sys.argv[sys.argv.index("--") + 1:]).returncode)\n')
    for name in ('bin/lore', 'bin/git-identity-check'):  # check_cmd compiles these too
        shutil.copy(ROOT / name, world.root / name)
    commit_pair(world)
    stale = world.root.parent / 'old-ops-worktree'
    git(world.ops, 'worktree', 'add', '-q', '--detach', str(stale), 'HEAD')
    (stale / 'instructions/fragments/projects.md').write_text('stale source\n')
    env = dict(world.env)
    for value in (None, str(stale), 'stale path with spaces'):
        selected = dict(env)
        if value is not None: selected['LORE_ASSEMBLY_OPS_ROOT'] = value
        result = subprocess.run(['just', 'check'], cwd=world.root, env=selected, capture_output=True)
        assert result.returncode == 0, result.stderr
        assert b'owner-root override' not in result.stderr


def test_version_one_inventory_does_not_freeze_current_policy_text(world):
    checkout = world.root
    source = checkout / 'instructions/fragments/core.md'
    source.write_bytes(source.read_bytes() + b'- Later reviewed policy.\n')
    assert inventory(checkout) == (IDS, {'mandatory'})


def test_later_policy_bytes_are_rendered_without_changing_historical_fixtures(world):
    source = world.root / 'instructions/fragments/core.md'
    original = source.read_bytes()
    updated = original + b'- Later reviewed policy.\n'
    source.write_bytes(updated)
    module = load_assembler(world)
    expected = world.initial.replace(module.scan_rules(original)['rendered'] + b'\n', module.scan_rules(updated)['rendered'] + b'\n', 1)
    add_last_fixture_rule(world, source)
    result = build(world, 'render')
    assert result.returncode == 0 and result.stdout == expected
    assert build(world).returncode == 0
    assert outputs(world)[0] == expected
    assert (world.root / 'tools/fixtures/instruction-assembly/initial.md').read_bytes() == \
        (ROOT / 'tools/fixtures/instruction-assembly/initial.md').read_bytes()

# Rule provenance: byte boundaries, honest unknowns and immutable subject bindings.
RULE_A = 'rule:' + 'a' * 32
RULE_B = 'rule:' + 'b' * 32
CLAUSE_A = 'clause:' + 'c' * 32


def marked(rule_id, content):
    return f'<!-- {rule_id} begin -->\n'.encode() + content + f'<!-- {rule_id} end -->\n'.encode()


@pytest.mark.parametrize('content', [b'- Keep intent.\n', 'A café.\n'.encode(), b'| A | B |\n|---|---|\n| x | y |\n'])
def test_rule_scan_byte_identity_and_offsets(world, content):
    module = load_assembler(world)
    source = b'## Heading\n\n' + marked(RULE_A, content) + marked(RULE_B, b'Paragraph.\n')
    scan = module.scan_rules(source)
    assert scan['rendered'] == b'## Heading\n\n' + content + b'Paragraph.\n'
    assert scan['rules'][0] == {'id': RULE_A, 'text': content.decode(), 'sha256': hashlib.sha256(content).hexdigest(),
                                'offset': 12, 'length': len(content)}
    reverse = module.scan_rules(marked(RULE_B, b'Paragraph.\n') + marked(RULE_A, content))
    assert reverse['rules'][1]['sha256'] == scan['rules'][0]['sha256']
    assert scan['uncovered'] == []


@pytest.mark.parametrize('source', [
    marked(RULE_A, b'x\n') + marked(RULE_A, b'y\n'),
    marked(RULE_A, marked(RULE_B, b'x\n')),
    marked(RULE_A, b'x\n').replace((RULE_A + ' end').encode(), (RULE_B + ' end').encode()),
    b'<!-- rule:broken begin -->\nx\n',
    b'```md\n' + marked(RULE_A, b'x\n') + b'```\n',
    marked(RULE_A, b'x\n')[:-1], marked(RULE_A, b'x\n') + b'\n',
    b'\xff\n', marked(RULE_A, b'x\n\n'),
])
def test_rule_marker_errors(world, source):
    with pytest.raises((ValueError, UnicodeError)):
        load_assembler(world).scan_rules(source)


def test_exclusion_block_boundaries(world):
    module = load_assembler(world)
    scan = module.scan_rules(b'## Heading\n\nIntro.\n\n```md\n\n# code\n```\n' + marked(RULE_A, b'- Rule.\n'))
    assert scan['uncovered'] == [dict(text='Intro.\n', start_line=3, end_line=3),
                                  dict(text='```md\n\n# code\n```\n', start_line=5, end_line=8)]
    record = module.new_rule_record(RULE_A, 'Rule', b'- Rule.\n')
    with pytest.raises(ValueError, match='add-rule.*exclusion'):
        module.validate_rule_set({RULE_A: record}, {'core': scan}, {})
    exclusions = {'core': [dict(text=b['text'], reason='example/connective prose') for b in scan['uncovered']]}
    module.validate_rule_set({RULE_A: record}, {'core': scan}, exclusions)
    exclusions['core'].append(dict(text='unused\n', reason='invalid'))
    with pytest.raises(ValueError, match='exclusion'):
        module.validate_rule_set({RULE_A: record}, {'core': scan}, exclusions)


def test_record_schema_and_bindings(world):
    module = load_assembler(world)
    record = module.new_rule_record(RULE_A, 'Keep intent', b'- Keep intent.\n')
    module.validate_rule(record)
    assert record['impact']['tier'] == 'unknown'
    assert record['events'] == record['assessments'] == []
    scan = module.scan_rules(marked(RULE_A, b'- Keep intent.\n'))
    module.validate_rule_set({RULE_A: record}, {'core': scan}, {})
    for change in ('extra', 'hash', 'missing', 'retired', 'dangling'):
        bad = json.loads(json.dumps(record))
        if change == 'extra': bad['extra'] = 1
        if change == 'hash': bad['revisions'][0]['sha256'] = '0' * 64
        if change == 'retired': bad['state'] = 'retired'
        if change == 'dangling': bad['relations'] = [{'kind': 'split_from', 'targets': [RULE_B]}]
        with pytest.raises(ValueError):
            module.validate_rule_set({} if change == 'missing' else {RULE_A: bad}, {'core': scan}, {})


def test_record_schema_clause_quote_and_retired_history(world):
    module = load_assembler(world)
    r = module.new_rule_record(RULE_A, 'Intent', b'- Keep intent.\n')
    rev = r['revisions'][0]
    clause = dict(id=CLAUSE_A, text='Keep intent.', offset=2, sha256=hashlib.sha256(b'Keep intent.').hexdigest(),
                  parent_sha256=rev['sha256'], overlaps=[])
    rev['clauses'].append(clause)
    module.validate_rule(r)
    clause['offset'] = 3
    with pytest.raises(ValueError, match='clause'):
        module.validate_rule(r)
    clause['offset'] = 2
    r['state'] = 'retired'
    module.validate_rule_set({RULE_A: r}, {}, {})


def test_record_schema_fixtures(world):
    module = load_assembler(world)
    fixtures = ROOT / 'tools/fixtures/rule-provenance'
    for name in ('simple', 'compound', 'historical-excerpt', 'reaffirmed'):
        module.validate_rule(json.loads((fixtures / (name + '.json')).read_text()))
    bad = json.loads((fixtures / 'invalid.json').read_text())
    with pytest.raises(ValueError): module.validate_rule(bad)
    for name, schema in module.rule_schemas().items():
        assert json.loads((ROOT / f'instructions/schemas/{name}.json').read_text()) == schema


def test_rule_reader_uses_selected_index(world):
    module = load_assembler(world)
    r = module.new_rule_record(RULE_A, 'Intent', b'- Keep intent.\n')
    path = world.root / 'instructions/rules' / (RULE_A[5:] + '.json')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(r))
    git(world.root, 'add', 'instructions/rules')
    path.write_text('invalid')
    assert module.read_rule_set(world.root, index=True)[RULE_A] == r
    with pytest.raises(ValueError): module.read_rule_set(world.root)


def test_record_schema_historical_and_duplicate_events(world):
    module = load_assembler(world)
    path = ROOT / 'tools/fixtures/rule-provenance/historical-excerpt.json'
    record = json.loads(path.read_bytes())
    module.validate_rule(record)
    record['events'].append(record['events'][0])
    with pytest.raises(ValueError, match='duplicate events'):
        module.validate_rule(record)
    record['events'].pop()
    record['assessments'] = [{'id': 'a1', 'kind': 'applicability', 'subject': record['events'][0]['subject']}]
    with pytest.raises(ValueError):
        module.validate_rule(record)


def authoring_world(world):
    path = world.root / 'instructions/assembly.toml'
    head, *blocks = path.read_text().split('\n[[fragments]]\n')
    path.write_text(head + '\n[[fragments]]\n' + blocks[0])
    shutil.rmtree(world.root / 'instructions/rules', ignore_errors=True)
    path = world.root / 'instructions/fragments/core.md'
    path.write_bytes(b'## Rules\n\n- First intent.\n\n- Second intent.\n')
    return path


def add_args(module, line=3, **kwargs):
    args = ['add-rule', 'core', '--start-line', str(line), '--end-line', str(line), '--title', kwargs.pop('title', 'First')]
    for key, value in kwargs.items(): args.extend(['--' + key.replace('_', '-'), value])
    return module.build_parser().parse_args(args)


def test_add_rule_skeleton_and_relations(world):
    path = authoring_world(world)
    old = path.read_bytes()
    result = invoke(world, 'add-rule', 'core', '--start-line', '3', '--end-line', '3', '--title', 'First')
    assert result.returncode == 0, result.stderr
    rid = re.search(rb'rule:[0-9a-f]{32}', result.stdout)[0].decode()
    module = load_assembler(world)
    scan = module.scan_rules(path.read_bytes())
    assert scan['rendered'] == old
    records = module.read_rule_set(world.root)
    assert records[rid] == module.new_rule_record(rid, 'First', b'- First intent.\n')
    before = json.dumps(records, sort_keys=True)
    module.add_rule(world.root, add_args(module, 7, split_from=rid, title='Second'))
    records = module.read_rule_set(world.root)
    second = next(r for r in records.values() if r['id'] != rid)
    assert second['relations'] == [{'kind': 'split_from', 'targets': [rid]}]
    assert json.dumps({rid: records[rid]}, sort_keys=True) == before
    with pytest.raises(ValueError): module.add_rule(world.root, add_args(module, 4))
    assert not git(world.root, 'diff', '--cached', '--name-only')


@pytest.mark.parametrize('extra', [['--split-from', RULE_B], ['--split-from', RULE_A, '--merged-from', RULE_B]])
def test_add_rule_rejects_invalid_predecessors(world, extra):
    path = authoring_world(world)
    before = path.read_bytes()
    result = invoke(world, 'add-rule', 'core', '--start-line', '3', '--end-line', '3', '--title', 'First', *extra)
    assert result.returncode != 0
    assert path.read_bytes() == before
    assert not list((world.root / 'instructions/rules').glob('*.json'))


def clause_record(module):
    return json.loads((ROOT / 'tools/fixtures/rule-provenance/compound.json').read_bytes())


def test_refresh_unique_quote_only(world):
    module = load_assembler(world)
    old = clause_record(module)
    changed = b'- Always use conventional commits.\n'
    updated = module.refresh_rule(old, changed, {})
    assert updated['revisions'][0] == old['revisions'][0]
    assert len(updated['revisions']) == 2
    assert updated['revisions'][-1]['clauses'][0]['offset'] == 13
    assert updated['assessments'] == old['assessments']
    assert module.refresh_rule(updated, changed, {}) == updated
    for data, count in [(b'- Different intent.\n', 0), (b'- conventional commits conventional commits\n', 2)]:
        with pytest.raises(ValueError, match=f'{count} matches'):
            module.refresh_rule(old, data, {})
    assert len(old['revisions']) == 1


def test_refresh_explicit_selector(world):
    module = load_assembler(world)
    old = clause_record(module)
    cid = old['revisions'][0]['clauses'][0]['id']
    changed = b'- Use clear commits.\n'
    updated = module.refresh_rule(old, changed, {cid: {'text': 'clear commits', 'offset': 6}})
    assert updated['revisions'][-1]['clauses'][0]['text'] == 'clear commits'
    assert updated['revisions'][0] == old['revisions'][0]
    retired = module.refresh_rule(old, changed, {cid: {'retire': True}})
    assert retired['revisions'][-1]['clauses'] == []
    with pytest.raises(ValueError): module.refresh_rule(old, changed, {cid: {'text': 'clear', 'offset': 0}})
    with pytest.raises(ValueError): module.refresh_rule(old, changed, {CLAUSE_A: {'retire': False}})


@pytest.mark.parametrize('explicit_selector', [False, True])
def test_targeted_refresh_leaves_other_stale_rules_untouched(world, explicit_selector):
    module = load_assembler(world)
    paths, scans = module.local_scans(world.root)
    rid = scans['core']['rules'][0]['id']
    old = clause_record(module); old['id'] = rid
    record_path = world.root / module.record_path(rid)
    record_path.write_bytes(module.manifest_bytes(old))
    changed = b'- Use clear commits.\n' if explicit_selector else b'- Always use conventional commits.\n'
    source = world.root / paths['core']
    source.write_bytes(marked(rid, changed))
    other = world.root / paths['git']
    other.write_bytes(other.read_bytes().replace(b'conventional', b'clear'))
    before = {p: p.read_bytes() for p in (world.root / 'instructions/rules').glob('*.json')}
    args = ['refresh', rid]
    if explicit_selector:
        selectors = world.root / 'selectors.json'
        selectors.write_text(json.dumps({CLAUSE_A: {'text': 'clear commits', 'offset': 6}}))
        args += ['--selectors', str(selectors)]
    result = invoke(world, *args)
    assert result.returncode == 0, result.stderr
    assert [p for p, data in before.items() if p.read_bytes() != data] == [record_path]
    updated = module.read_rule_set(world.root)[rid]
    assert updated['revisions'][:-1] == old['revisions']
    assert updated['revisions'][-1]['text'] == changed.decode()
    assert source.read_bytes() == marked(rid, changed)
    result = build(world, 'check')
    assert result.returncode == 1 and b'stale rule record' in result.stderr and b'git.md' in result.stderr


def test_add_rule_leaves_other_stale_rules_untouched(world):
    module = load_assembler(world)
    source = world.root / 'instructions/fragments/core.md'
    source.write_bytes(source.read_bytes().replace(b'Composition', b'Compose'))
    line = len(source.read_bytes().splitlines()) + 1
    source.write_bytes(source.read_bytes() + b'- New obligation.\n')
    before = {p: p.read_bytes() for p in (world.root / 'instructions/rules').glob('*.json')}
    result = invoke(world, 'add-rule', 'core', '--start-line', str(line), '--end-line', str(line), '--title', 'New')
    assert result.returncode == 0, result.stderr
    rid = re.search(rb'rule:[0-9a-f]{32}', result.stdout)[0].decode()
    assert module.read_rule_set(world.root)[rid]['revisions'][0]['text'] == '- New obligation.\n'
    assert all(p.read_bytes() == data for p, data in before.items())
    result = build(world, 'check')
    assert result.returncode == 1 and b'stale rule record' in result.stderr and b'core.md' in result.stderr


def test_authoring_stale_rule_still_rejects_dangling_relations(world):
    module = load_assembler(world)
    record = module.new_rule_record(RULE_A, 'Intent', b'- Old intent.\n')
    record['relations'] = [{'kind': 'split_from', 'targets': [RULE_B]}]
    scan = module.scan_rules(marked(RULE_A, b'- New intent.\n'))
    with pytest.raises(ValueError, match='dangling rule relation'):
        module.check_authoring_set({RULE_A: record}, {'core': scan})


def test_add_rule_staged_source_and_symlink(world):
    path = authoring_world(world)
    module = load_assembler(world)
    git(world.root, 'add', str(path))
    with pytest.raises(ValueError, match='unstage.*keeping.*refresh.*restage'):
        module.add_rule(world.root, add_args(module))
    git(world.root, 'reset', '--', str(path))
    target = world.root / 'safe-copy.md'
    path.rename(target)
    path.symlink_to(target)
    with pytest.raises(ValueError, match='symlink'): module.add_rule(world.root, add_args(module))


@pytest.mark.parametrize('fail_at', [1, 2, 3])
def test_add_rule_partial_creation_resume(world, monkeypatch, capsys, fail_at):
    path = authoring_world(world)
    module = load_assembler(world)
    original, replacements = module.os.replace, []
    def interrupt(src, dst):
        replacements.append(str(dst))
        if len(replacements) == fail_at: raise OSError('injected interruption')
        return original(src, dst)
    monkeypatch.setattr(module.os, 'replace', interrupt)
    with pytest.raises((ValueError, OSError), match='interruption'):
        module.add_rule(world.root, add_args(module))
    output = capsys.readouterr()
    rid = re.search(r'rule:[0-9a-f]{32}', output.out + output.err)[0]
    monkeypatch.setattr(module.os, 'replace', original)
    if fail_at > 1:
        with pytest.raises(ValueError): module.add_rule(world.root, add_args(module, resume=rid, title='Changed'))
    module.add_rule(world.root, add_args(module, resume=rid))
    assert [r['id'] for r in module.scan_rules(path.read_bytes())['rules']] == [rid]
    assert list(module.read_rule_set(world.root)) == [rid]
    assert not list((world.root / 'instructions/rules/pending').glob('*.json'))


def test_refresh_partial_and_missing_history(world, monkeypatch):
    path = authoring_world(world)
    module = load_assembler(world)
    module.add_rule(world.root, add_args(module, 5, title='Second'))
    module.add_rule(world.root, add_args(module))
    records = module.read_rule_set(world.root)
    git(world.root, 'add', '.')
    git(world.root, 'commit', '-qm', 'test: retain records')
    path.write_bytes(path.read_bytes().replace(b'intent.', b'new intent.'))
    args = module.build_parser().parse_args(['refresh'])
    replace = module.os.replace
    written = []
    def interrupt(src, dst):
        if written: raise OSError('injected interruption')
        replace(src, dst); written.append(dst)
    monkeypatch.setattr(module.os, 'replace', interrupt)
    with pytest.raises(ValueError, match='written.*unwritten'): module.refresh(world.root, args)
    monkeypatch.setattr(module.os, 'replace', replace)
    module.refresh(world.root, args)
    assert all(len(r['revisions']) == 2 for r in module.read_rule_set(world.root).values())
    module.refresh(world.root, args)
    assert all(len(r['revisions']) == 2 for r in module.read_rule_set(world.root).values())
    missing = world.root / 'instructions/rules' / (next(iter(records))[5:] + '.json')
    missing.unlink()
    with pytest.raises(ValueError, match='corruption.*restore'): module.refresh(world.root, args)


def test_refresh_batch_prevalidation_and_staged_record(world):
    path = authoring_world(world)
    module = load_assembler(world)
    old = clause_record(module)
    second = module.new_rule_record(RULE_B, 'Second', b'- Second intent.\n')
    directory = world.root / 'instructions/rules'
    directory.mkdir()
    for record in [old, second]: (directory / (record['id'][5:] + '.json')).write_bytes(module.manifest_bytes(record))
    path.write_bytes(b'## Rules\n\n' + marked(old['id'], b'- No matching quote.\n') + b'\n' + marked(RULE_B, b'- Second new intent.\n'))
    before = {p: p.read_bytes() for p in directory.glob('*.json')}
    args = module.build_parser().parse_args(['refresh'])
    with pytest.raises(ValueError, match='0 matches'): module.refresh(world.root, args)
    assert {p: p.read_bytes() for p in before} == before
    path.write_bytes(path.read_bytes().replace(b'No matching quote.', b'Use conventional commits.'))
    git(world.root, 'add', 'instructions/rules')
    with pytest.raises(ValueError, match='unstage'): module.refresh(world.root, args)


def test_refresh_selector_file_survives_partial_retry(world, monkeypatch):
    path = authoring_world(world)
    module = load_assembler(world)
    a = clause_record(module)
    b = json.loads(json.dumps(a)); b['id'] = RULE_B; b['revisions'][0]['clauses'][0]['id'] = 'clause:' + 'd' * 32
    directory = world.root / 'instructions/rules'; directory.mkdir()
    for record in (a, b): (directory / (record['id'][5:] + '.json')).write_bytes(module.manifest_bytes(record))
    path.write_bytes(b'## Rules\n\n' + marked(a['id'], b'- Use clear commits.\n') + b'\n' + marked(b['id'], b'- Use clear commits.\n'))
    selectors = world.root / 'selectors.json'
    selectors.write_text(json.dumps({r['revisions'][0]['clauses'][0]['id']: {'text': 'clear commits', 'offset': 6} for r in (a, b)}))
    args = module.build_parser().parse_args(['refresh', '--selectors', str(selectors)])
    replace = module.os.replace; completed = []
    def interrupt(src, dst):
        if completed: raise OSError('injected interruption')
        replace(src, dst); completed.append(dst)
    monkeypatch.setattr(module.os, 'replace', interrupt)
    with pytest.raises(ValueError): module.refresh(world.root, args)
    monkeypatch.setattr(module.os, 'replace', replace)
    module.refresh(world.root, args)
    assert all(len(r['revisions']) == 2 for r in module.read_rule_set(world.root).values())
    module.refresh(world.root, args)


def test_add_rule_refuses_record_directory_symlink(world):
    authoring_world(world)
    module = load_assembler(world)
    directory = world.root / 'elsewhere'; directory.mkdir()
    (world.root / 'instructions/rules').symlink_to(directory, target_is_directory=True)
    with pytest.raises(ValueError, match='symlink'): module.add_rule(world.root, add_args(module))
    assert not list(directory.iterdir())


def judgment_world(module):
    record = module.new_rule_record(RULE_A, 'Standing preference', b'- Use conventional commits.\n')
    record['impact'] = dict(tier='high', categories=['permissions'], reason='Fixture permission consequence.')
    scan = module.scan_rules(marked(RULE_A, record['revisions'][0]['text'].encode()))
    context = dict(schema=1, name='claude', model=dict(value='model-a', reason=None),
                   harness=dict(name='claude-code', version='1', reason=None),
                   instructions=[dict(ref=RULE_A, owner='lore', sha256=record['revisions'][0]['sha256'], reason=None),
                                 dict(ref='guide', owner='external', sha256='1' * 64, reason=None),
                                 dict(ref='profile', owner='external', sha256='2' * 64, reason=None),
                                 dict(ref=module.ARTIFACT, owner='lore', sha256='3' * 64, reason=None)],
                   environment={'sandbox': dict(value='isolated', reason=None)})
    return record, {'core': scan}, context


def assessment(record, context, kind='applicability', ident='a1'):
    context = json.loads(json.dumps(context)); context.pop('schema')
    results = dict(applicability=dict(verdict='applicable', goal='Preserve intent.', conditions='This fixture context.', rationale='Observed fixture fit.'),
                   approval=dict(verdict='accepted', authority='human', target=dict(binding='revision', id=record['id'], sha256=record['revisions'][0]['sha256'])),
                   effectiveness=dict(mode='experiment', procedure='A fixed fixture comparison.', comparator='Without intervention.', outcome='No improvement.', limitations=['Synthetic case.'],
                       cases=[dict(id='case-1', inputs={'artifact': '3' * 64}, observations='No improvement.', count=0, unit='successes',
                                   selected_at='2026-10-01T00:00:00Z', executed_at='2026-10-02T00:00:00Z', intervention='Rule present.')]))
    return dict(schema=1, id=ident, kind=kind, subject=dict(binding='revision', id=record['id'], sha256=record['revisions'][0]['sha256']),
                question='Does this rule fit?', assessor=dict(label='human', session=None), recorded_at='2026-10-02T00:00:00Z', evidence=[], context=context,
                instruction_dependencies=dict(items=[dict(ref='guide', sha256='1' * 64), dict(ref='profile', sha256='2' * 64)], rationale='These establish the relevant policy.'),
                result=results[kind], limitations=['Fixture only.'], supersedes=[])


def finding_kinds(report, context=None):
    return {f['kind'] for f in report['findings'] if context is None or f['context'] == context}


@pytest.mark.parametrize('removed', ['rule', 'clause'])
def test_review_retired_dependency_cannot_match_old_snapshot(world, removed):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    other = module.new_rule_record(RULE_B, 'Dependency', b'- Keep a dependency.\n')
    ref, sha = RULE_B, other['revisions'][0]['sha256']
    if removed == 'rule':
        other['state'] = 'retired'
    else:
        rev = other['revisions'][0]
        ref = 'clause:' + 'd' * 32
        sha = module.digest(b'dependency')
        rev['clauses'] = [dict(id=ref, text='dependency', offset=9, sha256=sha,
                               parent_sha256=rev['sha256'], overlaps=[])]
        other = module.refresh_rule(other, b'- Keep a replacement.\n', {ref: {'retire': True}})
        scans['other'] = module.scan_rules(marked(RULE_B, b'- Keep a replacement.\n'))
    ctx['instructions'].insert(1, dict(ref=ref, owner='lore', sha256=sha, reason=None))
    r['assessments'] = [assessment(r, ctx), assessment(r, ctx, 'effectiveness', 'e1')]
    for a in r['assessments']:
        a['instruction_dependencies']['items'].insert(0, dict(ref=ref, sha256=sha))
    records = {r['id']: r, RULE_B: other}
    module.validate_rule_set(records, scans, {})
    report = module.assess_rules(records, [ctx], scans)
    kinds = {f['kind'] for f in report['findings'] if f['subject'] == r['id']}
    assert {'currency-unverifiable', 'uncertain-applicability', 'untested-effectiveness'} <= kinds
    assert any(ref in d for d in report['contexts'][0]['diagnostics'])


@pytest.mark.parametrize('clause', [False, True])
def test_review_subject_order_against_dependencies(world, clause):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    if clause:
        r['revisions'][0]['clauses'] = clause_record(module)['revisions'][0]['clauses']
    a = assessment(r, ctx)
    if clause:
        c = r['revisions'][0]['clauses'][0]
        a['subject'] = dict(binding='revision', id=c['id'], sha256=c['sha256'])
    r['assessments'] = [a]
    target = json.loads(json.dumps(ctx))
    target['instructions'].insert(2, target['instructions'].pop(0))
    module.validate_rule_set({r['id']: r}, scans, {})
    report = module.assess_rules({r['id']: r}, [target], scans)
    assert 'stale-assessment' in finding_kinds(report)
    assert any('order' in d for f in report['findings'] for d in f['differences'])


@pytest.mark.parametrize('field', ['subject', 'quality'])
@pytest.mark.parametrize('target', ['missing-owner', 'missing-source', 'valid'])
def test_review_qualified_singular_sources(world, field, target):
    module = load_assembler(world)
    r = json.loads((ROOT / 'tools/fixtures/rule-provenance/historical-excerpt.json').read_bytes())
    other = module.new_rule_record(RULE_B, 'Source owner', b'- Keep evidence.\n')
    other['state'] = 'retired'
    other['sources'] = json.loads(json.dumps(r['sources']))
    ref = (RULE_B if target != 'missing-owner' else 'rule:' + 'f' * 32) + '#' + ('missing' if target == 'missing-source' else 'source-1')
    event = r['events'][0]
    if field == 'subject': event['subject']['source'] = ref
    else: event['claim']['evidence_quality'][0]['source'] = ref
    records = {r['id']: r, RULE_B: other}
    scans = {'core': module.scan_rules(marked(r['id'], r['revisions'][0]['text'].encode()))}
    if target == 'valid': module.validate_rule_set(records, scans, {})
    else:
        with pytest.raises(ValueError, match='reference'): module.validate_rule_set(records, scans, {})


@pytest.mark.parametrize('case', ['self-cycle', 'cycle', 'cross-kind', 'cross-subject', 'valid'])
def test_review_qualified_supersession(world, case):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    old = assessment(r, ctx)
    old['result']['verdict'] = 'not-applicable'
    new = assessment(r, ctx, 'effectiveness' if case == 'cross-kind' else 'applicability', 'a2')
    new['supersedes'] = [r['id'] + '#' + ('a2' if case == 'self-cycle' else 'a1')]
    if case == 'cycle': old['supersedes'] = [r['id'] + '#a2']
    if case == 'cross-subject':
        c = clause_record(module)['revisions'][0]['clauses'][0]
        r['revisions'][0]['clauses'] = [c]
        new['subject'] = dict(binding='revision', id=c['id'], sha256=c['sha256'])
    r['assessments'] = [old, new]
    if case != 'valid':
        with pytest.raises(ValueError, match='supersess|superseding'): module.validate_rule_set({r['id']: r}, scans, {})
    else:
        module.validate_rule_set({r['id']: r}, scans, {})
        assert 'uncertain-applicability' not in finding_kinds(module.assess_rules({r['id']: r}, [ctx], scans))


@pytest.mark.parametrize('case', ['valid', 'cycle', 'cross-kind', 'cross-subject', 'missing'])
def test_review_cross_record_supersession(world, case):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    c = clause_record(module)['revisions'][0]['clauses'][0]
    r['revisions'][0]['clauses'] = [c]
    other = json.loads(json.dumps(r)); other['id'] = RULE_B; other['state'] = 'retired'
    old = assessment(other, ctx)
    new = assessment(r, ctx, 'effectiveness' if case == 'cross-kind' else 'applicability')
    old['subject'] = new['subject'] = dict(binding='revision', id=c['id'], sha256=c['sha256'])
    old['result']['verdict'] = 'not-applicable'
    new['supersedes'] = [RULE_B + '#' + ('missing' if case == 'missing' else 'a1')]
    if case == 'cycle': old['supersedes'] = [RULE_A + '#a1']
    if case == 'cross-subject': old['subject'] = dict(binding='revision', id=RULE_B, sha256=other['revisions'][0]['sha256'])
    r['assessments'], other['assessments'] = [new], [old]
    records = {RULE_A: r, RULE_B: other}
    if case != 'valid':
        with pytest.raises(ValueError, match='supersess|superseding|reference'): module.validate_rule_set(records, scans, {})
    else:
        module.validate_rule_set(records, scans, {})
        report = module.assess_rules(records, [ctx], scans)
        assert not any(d['subject'] == c['id'] and d['kind'] == 'uncertain-applicability'
                       for f in report['findings'] for d in f['details'])


@pytest.mark.parametrize('stale', [False, True])
@pytest.mark.parametrize('qualified', [False, True])
@pytest.mark.parametrize('ident', ['a1', RULE_A + '#a1'])
def test_cross_record_finding_preserves_evidence_owner(world, stale, qualified, ident):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    c = clause_record(module)['revisions'][0]['clauses'][0]
    r['revisions'][0]['clauses'] = [c]
    r['sources'] = json.loads((ROOT / 'tools/fixtures/rule-provenance/historical-excerpt.json').read_bytes())['sources']
    other = json.loads(json.dumps(r)); other['id'] = RULE_B; other['state'] = 'retired'
    other['sources'][0]['locator']['reference'] = 'Different evidence from the retired owner.'
    a = assessment(other, ctx, ident=ident)
    a['subject'] = dict(binding='revision', id=c['id'], sha256=c['sha256'])
    a['result']['verdict'] = 'not-applicable'
    a['evidence'] = [RULE_A + '#source-1' if qualified else 'source-1']
    r['assessments'] = [assessment(r, ctx)]
    other['assessments'] = [a]
    records = {RULE_A: r, RULE_B: other}
    module.validate_rule_set(records, scans, {})
    if stale: ctx['model']['value'] = 'different-model'
    report = module.assess_rules(records, [ctx], scans)
    kind = 'stale-assessment' if stale else 'uncertain-applicability'
    detail = next(d for f in report['findings'] for d in f['details'] if d['subject'] == c['id'] and d['kind'] == kind)
    assert detail['evidence'] == [(RULE_A if qualified else RULE_B) + '#source-1']
    if stale: assert RULE_B + '#' + ident in detail['reason']


def test_local_assessment_id_with_separator_keeps_explicit_owner(world):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    ident = RULE_B + '#a1'
    r['assessments'] = [assessment(r, ctx, ident=ident)]
    module.validate_rule_set({RULE_A: r}, scans, {})
    ctx['model']['value'] = 'different-model'
    report = module.assess_rules({RULE_A: r}, [ctx], scans)
    finding = next(f for f in report['findings'] if f['kind'] == 'stale-assessment')
    assert finding['reason'] == 'Recorded judgment differs: ' + RULE_A + '#' + ident


def test_warning_dimensions_and_reaffirmation(world):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    report = module.assess_rules({r['id']: r}, [ctx], scans)
    assert finding_kinds(report) == {'unknown-origin', 'uncertain-applicability', 'untested-effectiveness'}
    reaffirmed = json.loads((ROOT / 'tools/fixtures/rule-provenance/reaffirmed.json').read_bytes())
    r['sources'], r['events'] = reaffirmed['sources'], reaffirmed['events']
    report = module.assess_rules({r['id']: r}, [ctx], scans)
    assert 'unknown-origin' not in finding_kinds(report)
    assert report['history'][0]['subjects'][0]['origin'] == 'reaffirmed-current'
    assert report['history'][0]['subjects'][0]['historic_authorship'] == 'unknown'
    r['events'][0]['claim']['adoption']['target'] = dict(binding='scope', reference='task:example', revision=None, scope='Plan scope only.')
    assert 'unknown-origin' in finding_kinds(module.assess_rules({r['id']: r}, [ctx], scans))
    r['assessments'] = [assessment(r, ctx), assessment(r, ctx, 'effectiveness', 'e1')]
    report = module.assess_rules({r['id']: r}, [ctx], scans)
    assert finding_kinds(report) == {'unknown-origin'}  # Negative experiment is tested.
    negative = assessment(r, ctx, ident='a2'); negative['result']['verdict'] = 'not-applicable'
    r['assessments'].append(negative)
    assert 'uncertain-applicability' in finding_kinds(module.assess_rules({r['id']: r}, [ctx], scans))
    negative['supersedes'] = ['a1']
    negative['result']['verdict'] = 'applicable'
    assert 'uncertain-applicability' not in finding_kinds(module.assess_rules({r['id']: r}, [ctx], scans))
    changed = b'- Use clear conventional commits.\n'
    r = module.refresh_rule(r, changed, {})
    scans = {'core': module.scan_rules(marked(r['id'], changed))}
    ctx['instructions'][0]['sha256'] = module.digest(changed)
    assert 'stale-assessment' in finding_kinds(module.assess_rules({r['id']: r}, [ctx], scans))


@pytest.mark.parametrize('change,expected', [('model', 'stale-assessment'), ('harness', 'stale-assessment'),
    ('dependency', 'stale-assessment'), ('order', 'stale-assessment'), ('environment', 'stale-assessment'),
    ('unknown', 'currency-unverifiable'), ('absent-declaration', 'currency-unverifiable'),
    ('stale-snapshot', 'currency-unverifiable'), ('artifact', 'unassessed-context-drift')])
def test_context_dependencies_and_multiple_targets(world, change, expected):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    r['assessments'] = [assessment(r, ctx)]
    target = json.loads(json.dumps(ctx)); target['name'] = 'codex'
    if change == 'model': target['model']['value'] = 'model-b'
    elif change == 'harness': target['harness']['version'] = '2'
    elif change == 'dependency': target['instructions'][1]['sha256'] = '9' * 64
    elif change == 'order': target['instructions'][1:3] = reversed(target['instructions'][1:3])
    elif change == 'environment': target['environment']['sandbox']['value'] = 'shared'
    elif change == 'unknown': target['model'] = dict(value=None, reason='Not observable.')
    elif change == 'absent-declaration': r['assessments'][0]['instruction_dependencies'] = dict(items=[], rationale=None)
    elif change == 'stale-snapshot': target['instructions'][0]['sha256'] = '9' * 64
    else: target['instructions'][-1]['sha256'] = '9' * 64
    report = module.assess_rules({r['id']: r}, [ctx, target], scans)
    assert {c['name'] for c in report['contexts']} == {'claude', 'codex'}
    assert expected in finding_kinds(report, 'codex')
    if change == 'artifact':
        assert 'stale-assessment' not in finding_kinds(report, 'codex')
        assert 'uncertain-applicability' not in finding_kinds(report, 'codex')
    elif change != 'absent-declaration':
        assert 'stale-assessment' not in finding_kinds(report, 'claude')
    if expected == 'currency-unverifiable': assert 'uncertain-applicability' in finding_kinds(report, 'codex')
    assert report == module.assess_rules({r['id']: r}, [target, ctx], scans)


@pytest.mark.parametrize('authored', ['clause', 'container'])
@pytest.mark.parametrize('adopted', [None, 'clause', 'container'])
def test_warning_group_preserves_unresolved_dimensions(world, authored, adopted):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    r['revisions'][0]['clauses'] = clause_record(module)['revisions'][0]['clauses']
    clause = r['revisions'][0]['clauses'][0]
    subjects = dict(container=dict(binding='revision', id=r['id'], sha256=r['revisions'][0]['sha256']),
                    clause=dict(binding='revision', id=clause['id'], sha256=clause['sha256']))
    fixture = json.loads((ROOT / 'tools/fixtures/rule-provenance/reaffirmed.json').read_bytes())
    r['sources'] = fixture['sources']
    event = fixture['events'][0]
    event['subject'] = subjects[authored]
    event['kind'] = 'proposal'
    event['claim']['authorship'].update(actor='agent', basis='observed', role='wording')
    event['claim']['evidence_quality'][0]['quality'] = 'originating-request/proposal'
    event['claim']['adoption'] = dict(status='none-recovered', actor=None, target=None, evidence=[], covers_clauses=False)
    r['events'] = [event]
    if adopted:
        adoption = json.loads((ROOT / 'tools/fixtures/rule-provenance/reaffirmed.json').read_bytes())['events'][0]
        adoption.update(id='adoption', subject=subjects[adopted])
        adoption['claim']['adoption'].update(target=subjects[adopted], covers_clauses=False)
        r['events'].append(adoption)
    report = module.assess_rules({r['id']: r}, [ctx], scans)
    # Exercise the JSON projection as well as both human renderers.
    report = json.loads(module.manifest_bytes(report))
    groups = [f for f in report['findings'] if f['kind'] == 'unknown-origin']
    assert len(groups) == 1
    group = groups[0]
    unresolved = [name for name in subjects if name != adopted]
    assert {f['subject'] for f in group['details']} == {subjects[name]['id'] for name in unresolved}
    unknown_history = any(name != authored for name in unresolved)
    assert ('Historic authorship unresolved' in group['reason']) == unknown_history
    assert 'no evidenced exact-current human adoption' in group['reason']
    assert group['reason'] in module.provenance_text(report)
    assert group['reason'] in module.warning_summary(report, report, {r['id']})
    assert group['sha256'] == r['revisions'][0]['sha256']
    assert len(group['clauses']) == ('clause' in unresolved)
    assert group['evidence'] == [] and group['differences'] == []
    history = {s['subject']: s for s in report['history'][0]['subjects']}
    for name, subject in subjects.items():
        assert history[subject['id']]['historic_authorship'] == ('recorded' if name == authored else 'unknown')
        assert history[subject['id']]['current_adoption'] == (name == adopted)


def test_warning_output_is_bounded(world):
    module = load_assembler(world)
    records, raw = {}, b'## Rules\n\n'
    for n in range(100):
        rid = f'rule:{n:032x}'
        r = module.new_rule_record(rid, f'Rule {n}', f'- Rule {n}.\n'.encode())
        r['impact'] = dict(tier='high' if n % 2 else 'work', categories=[], reason='Fixture classification.')
        records[rid] = r; raw += marked(rid, r['revisions'][0]['text'].encode())
    report = module.assess_rules(records, [], {'core': module.scan_rules(raw)})
    assert len(report['contexts']) == 1
    assert report['contexts'][0]['diagnostics']
    assert report['coverage']['rules'] == 100
    initial = module.warning_summary(report, None, set(records))
    assert 'baseline unavailable' in initial and 'rule:' not in initial
    quiet = module.warning_summary(report, report, set())
    assert 'rule:' not in quiet and len(quiet.splitlines()) <= 3
    changed = module.warning_summary(report, report, set(records))
    details = [line for line in changed.splitlines() if 'rule:' in line]
    assert len(details) == 5
    assert all('untested-effectiveness' not in line for line in details)
    assert 'omitted' in changed


def test_warning_provenance_cli_filters_and_json(world):
    path = authoring_world(world)
    module = load_assembler(world)
    module.add_rule(world.root, add_args(module, 5, title='Second'))
    module.add_rule(world.root, add_args(module))
    result = invoke(world, 'provenance', '--json')
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report['coverage']['rules'] == 2
    result = invoke(world, 'provenance', '--json', '--tier', 'high')
    assert json.loads(result.stdout)['findings'] == []
    result = invoke(world, 'provenance', '--warning', 'unknown-origin')
    assert result.returncode == 0 and b'unknown-origin' in result.stdout
    assert b'untested-effectiveness' not in result.stdout


def test_reaffirmation_batch_and_clause_scope(world):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    fixture = json.loads((ROOT / 'tools/fixtures/rule-provenance/reaffirmed.json').read_bytes())
    r['sources'], r['events'] = fixture['sources'], fixture['events']
    clause = clause_record(module)['revisions'][0]['clauses'][0]
    r['revisions'][0]['clauses'] = [clause]
    report = module.assess_rules({r['id']: r}, [ctx], scans)
    assert 'unknown-origin' not in finding_kinds(report)
    r['events'][0]['claim']['adoption']['covers_clauses'] = False
    report = module.assess_rules({r['id']: r}, [ctx], scans)
    origin = next(f for f in report['findings'] if f['kind'] == 'unknown-origin')
    assert origin['subject'] == r['id'] and origin['clauses'][0]['subject'] == clause['id']
    assert origin['sha256'] == r['revisions'][0]['sha256']
    second = json.loads(json.dumps(r)); second['id'] = RULE_B
    second['revisions'][0]['clauses'] = []
    second['events'][0]['subject']['id'] = RULE_B
    second['events'][0]['claim']['adoption']['target']['id'] = RULE_B
    scans['other'] = module.scan_rules(marked(RULE_B, second['revisions'][0]['text'].encode()))
    ctx['instructions'].append(dict(ref=RULE_B, owner='lore', sha256=second['revisions'][0]['sha256'], reason=None))
    report = module.assess_rules({r['id']: r, RULE_B: second}, [ctx], scans)
    assert not any(f['subject'] == RULE_B and f['kind'] == 'unknown-origin' for f in report['findings'])


@pytest.mark.parametrize('case', ['extra-result', 'bad-case-hash', 'cross-kind-supersedes', 'cycle', 'self-container-dependency'])
def test_warning_claim_validation(world, case):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    a = assessment(r, ctx)
    r['assessments'] = [a]
    if case == 'extra-result': a['result']['extra'] = True
    elif case == 'bad-case-hash':
        r['assessments'] = [assessment(r, ctx, 'effectiveness')]
        r['assessments'][0]['result']['cases'][0]['inputs']['artifact'] = 123
    elif case == 'cross-kind-supersedes':
        b = assessment(r, ctx, 'effectiveness', 'b'); b['supersedes'] = ['a1']; r['assessments'].append(b)
    elif case == 'cycle':
        b = assessment(r, ctx, ident='b'); b['supersedes'] = ['a1']; a['supersedes'] = ['b']; r['assessments'].append(b)
    else:
        c = clause_record(module)['revisions'][0]['clauses'][0]; r['revisions'][0]['clauses'] = [c]
        a['subject'] = dict(binding='revision', id=c['id'], sha256=c['sha256'])
        a['instruction_dependencies']['items'].append(dict(ref=r['id'], sha256=r['revisions'][0]['sha256']))
    with pytest.raises(ValueError): module.validate_rule(r)
    if case == 'extra-result':
        with pytest.raises(ValueError): module.validate_schema(r, module.rule_schemas()['rule'], 'rule')


def test_rule_manifest_delivery_and_evidence_independence(world):
    assert build(world).returncode == 0
    artifact, raw = outputs(world)
    assert artifact == world.initial
    manifest = json.loads(raw)
    assert manifest['version'] == 2
    module = load_assembler(world)
    for fragment in manifest['fragments']:
        owner = world.root if fragment['owner'] == 'lore' else world.ops
        source = (owner / fragment['source']).read_bytes()
        assert fragment['sha256'] == module.digest(source)
        assert fragment['rendered_sha256'] == module.digest(artifact[fragment['offset']:fragment['offset'] + fragment['length']])
        for rule in fragment['rules']:
            data = artifact[rule['offset']:rule['offset'] + rule['length']]
            assert module.digest(data) == rule['sha256']
            record = json.loads((world.root / rule['record']).read_bytes())
            assert record['id'] == rule['id']
            record['purpose'] = dict(text='Paraphrase: fixture evidence grew.', basis='inferred', sources=[])
            (world.root / rule['record']).write_bytes(module.manifest_bytes(record))
    assert build(world, 'check').returncode == 0
    assert build(world).returncode == 0
    assert outputs(world) == (artifact, raw)


@pytest.mark.parametrize('kind', ['record', 'schema', 'exclusion'])
def test_rule_manifest_staged_views(world, kind):
    module = load_assembler(world)
    if kind == 'record':
        path = next((world.root / 'instructions/rules').glob('*.json'))
    elif kind == 'schema': path = world.root / 'instructions/schemas/rule.json'
    else:
        path = world.root / 'instructions/rules/exclusions/core.json'; path.parent.mkdir(exist_ok=True)
        path.write_bytes(module.manifest_bytes(dict(schema=1, fragment='core', entries=[])))
    commit_pair(world)
    valid = path.read_bytes()
    path.write_bytes(b'{}\n')
    git(world.root, 'add', str(path))
    path.write_bytes(valid)
    result = build(world, 'check')
    assert result.returncode == 1, result.stdout
    git(world.root, 'reset', '--', str(path))
    if kind == 'record':
        data = json.loads(valid); data['title'] += ' revised'; valid = module.manifest_bytes(data)
    elif kind == 'schema': valid += b'\n'
    else: valid += b'\n'
    path.write_bytes(valid)
    git(world.root, 'add', str(path))
    path.write_bytes(b'invalid disk')
    assert build(world, 'check').returncode == 0
    assert build(world, 'check', '--working-tree').returncode == 1


@pytest.mark.parametrize('kind', ['record', 'schema', 'exclusion'])
@pytest.mark.parametrize('operation', ['delete', 'rename'])
def test_rule_manifest_staged_deletion(world, kind, operation):
    module = load_assembler(world)
    if kind == 'record': path = next((world.root / 'instructions/rules').glob('*.json'))
    elif kind == 'schema': path = world.root / 'instructions/schemas/rule.json'
    else:
        source = world.root / 'instructions/fragments/core.md'
        source.write_bytes(source.read_bytes() + b'Connective prose.\n')
        path = world.root / 'instructions/rules/exclusions/core.json'; path.parent.mkdir(exist_ok=True)
        path.write_bytes(module.manifest_bytes(dict(schema=1, fragment='core', entries=[dict(text='Connective prose.\n', reason='Fixture connection only.')])))
    commit_pair(world)
    before = path.read_bytes()
    if operation == 'delete': git(world.root, 'rm', str(path))
    else: git(world.root, 'mv', str(path), str(path) + '.renamed')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(before)
    result = build(world, 'check')
    assert result.returncode == 1, result.stdout


def test_rule_manifest_diagnoses_unmarked_and_stale(world):
    commit_pair(world)
    source = world.root / 'instructions/fragments/core.md'
    before = source.read_bytes()
    source.write_bytes(before + b'- New obligation.\n')
    result = build(world, 'check')
    assert result.returncode == 1 and b'add-rule' in result.stderr and b'exclusion' in result.stderr and b'line' in result.stderr
    source.write_bytes(before.replace(b'Composition', b'Compose'))
    git(world.root, 'add', str(source))
    result = build(world, 'check')
    assert result.returncode == 1
    assert all(word in result.stderr for word in [b'core.md', b'unstage', b'keeping', b'refresh', b'inspect', b'restage'])


def test_rule_manifest_version_and_head_catalog_authority(world):
    commit_pair(world)
    path = world.root / 'instructions/AGENTS.manifest.json'
    data = json.loads(path.read_bytes()); data['version'] = 1; path.write_text(json.dumps(data))
    assert build(world, 'check', '--working-tree').returncode == 1
    git(world.root, 'add', str(path)); git(world.root, 'commit', '-qm', 'test: obsolete committed manifest')
    assert build(world, 'render').returncode == 0
    assert build(world).returncode == 0
    catalog = world.root / 'instructions/assembly.toml'; catalog.write_text(catalog.read_text().replace('classification = "mandatory"', 'classification = "adaptable"', 1))
    assert b'mandatory' in build(world).stderr


def add_last_fixture_rule(world, source):
    line = len(source.read_bytes().splitlines())
    result = invoke(world, 'add-rule', 'core', '--start-line', str(line), '--end-line', str(line), '--title', 'Fixture addition')
    assert result.returncode == 0, result.stderr


GENERATED_PROJECTS = 'owner = "lore"\nsource = "instructions/fragments/projects.md"\ngenerated = "tasks-resolve"\n'
VERSION_ONE_PROJECTS = 'owner = "ops"\nsource = "instructions/fragments/projects.md"\n'


def historical_pair(world):
    """Commit a version-one pair: the pinned assembler, unmarked sources, and the catalog
    with the Projects input still owned by ops."""
    module = load_assembler(world)
    catalog = world.root / 'instructions/assembly.toml'
    paths = [world.root / 'bin/assemble-instructions', catalog] + list((world.root / 'instructions/fragments').glob('*.md'))
    saved = {p: p.read_bytes() for p in paths}
    for path in paths[2:]:
        if b'<!-- rule:' in saved[path]: path.write_bytes(module.scan_rules(saved[path])['rendered'])
    paths[0].write_bytes(git(ROOT, 'show', 'e73938cf41ca425c45dfb132947041dddfea4fd5:bin/assemble-instructions'))
    assert catalog.read_text().count(GENERATED_PROJECTS) == 1
    catalog.write_text(catalog.read_text().replace(GENERATED_PROJECTS, VERSION_ONE_PROJECTS))
    commit_pair(world)
    revision = git(world.root, 'rev-parse', 'HEAD').decode().strip()
    for path, data in saved.items(): path.write_bytes(data)
    return revision


def test_git_pilot_claim_boundaries(world):
    module = load_assembler(world)
    r = clause_record(module)
    pilot = json.loads((ROOT / 'tools/fixtures/rule-provenance/historical-excerpt.json').read_bytes())
    r['events'], r['sources'] = pilot['events'], pilot['sources']
    event = r['events'][0]
    event['subject']['id'] = r['revisions'][0]['clauses'][0]['id']
    module.validate_rule(r)  # Historical clause origins do not require whole old prose.
    assert event['occurred_at'] is None and event['claim']['authorship']['actor'] == 'unknown'
    _, scans, ctx = judgment_world(module)
    event['claim']['adoption'] = dict(status='authorized-scope', actor='human', target=dict(binding='scope', reference='task:fixture', revision=None, scope='Named work only.'), evidence=['source-1'], covers_clauses=False)
    assert 'unknown-origin' in finding_kinds(module.assess_rules({r['id']: r}, [ctx], scans))
    a = assessment(r, ctx); a['subject'] = event['subject']; r['assessments'] = [a]
    with pytest.raises(ValueError): module.validate_rule(r)
    r['assessments'] = []
    event['claim']['adoption']['status'] = 'accepted'
    event['claim']['adoption']['target'] = dict(binding='revision', id=r['id'], sha256=r['revisions'][0]['sha256'])
    with pytest.raises(ValueError, match='historical'): module.validate_rule(r)


def test_git_pilot_unknown_commit_locator(world):
    module = load_assembler(world)
    r = module.new_rule_record(RULE_A, 'Uncommitted', b'- Keep this.\n')
    r['revisions'][0]['locator'] = dict(kind='git', owner='lore', path='instructions/fragments/core.md', revision=None, reference='Uncommitted text, identified by subject hash.')
    module.validate_rule(r)
    r['revisions'][0]['locator']['revision'] = 'HEAD'
    with pytest.raises(ValueError): module.validate_rule(r)


def test_git_pilot_authoring_workflow(world):
    commit_pair(world)
    module = load_assembler(world)
    source = world.root / 'instructions/fragments/core.md'
    source.write_bytes(source.read_bytes() + b'- New standing preference.\n')
    rejected = build(world, 'check')
    assert b'add-rule' in rejected.stderr and b'exclusion' in rejected.stderr
    line = len(source.read_bytes().splitlines())
    result = invoke(world, 'add-rule', 'core', '--start-line', str(line), '--end-line', str(line), '--title', 'New preference')
    assert result.returncode == 0, result.stderr
    rid = re.search(rb'rule:[0-9a-f]{32}', result.stdout)[0].decode()
    path = world.root / module.record_path(rid); r = json.loads(path.read_bytes())
    r['impact'] = dict(tier='low', categories=['style'], reason='Fixture standing style preference.')
    adopted = json.loads((ROOT / 'tools/fixtures/rule-provenance/reaffirmed.json').read_bytes())
    r['sources'], r['events'] = adopted['sources'], adopted['events']
    subject = dict(binding='revision', id=rid, sha256=r['revisions'][0]['sha256'])
    r['events'][0]['subject'] = subject; r['events'][0]['claim']['adoption']['target'] = subject
    path.write_bytes(module.manifest_bytes(r))
    assert build(world).returncode == 0
    before = outputs(world)
    r['purpose'] = dict(text='Paraphrase: keep a fixture preference.', basis='inferred', sources=['source-1'])
    path.write_bytes(module.manifest_bytes(r))
    assert build(world, 'check').returncode == 0 and outputs(world) == before
    commit_pair(world)
    source.write_bytes(source.read_bytes().replace(b'New standing preference', b'Edited standing preference'))
    git(world.root, 'add', str(source))
    stale = build(world, 'check')
    assert stale.returncode == 1 and b'unstage' in stale.stderr and b'keeping' in stale.stderr
    assert invoke(world, 'refresh').returncode == 1
    git(world.root, 'reset', '--', str(source))
    assert invoke(world, 'refresh').returncode == 0
    assert build(world).returncode == 0
    git(world.root, 'add', '.')
    assert build(world, 'check').returncode == 0
    _, _, ctx = judgment_world(module)
    ctx['instructions'] = [dict(ref=rid, owner='lore', sha256=json.loads(path.read_bytes())['revisions'][-1]['sha256'], reason=None)]
    paths=[]
    for name in ('claude', 'codex'):
        ctx['name']=name;ctx['harness']['name']=name
        target=world.root/(name+'.json');target.write_bytes(module.manifest_bytes(ctx));paths.extend(['--context',str(target)])
    result=invoke(world,'provenance','--json',*paths)
    assert result.returncode==0,result.stderr
    report=json.loads(result.stdout)
    assert {c['name'] for c in report['contexts']}=={'claude','codex'}
    assert len([f for f in report['findings'] if f['subject']==rid and f['kind']=='unknown-origin'])==2


def test_refresh_reverted_revision_preserves_its_clauses(world):
    path = authoring_world(world); module = load_assembler(world)
    record = clause_record(module); original = record['revisions'][0]['text'].encode()
    cid = record['revisions'][0]['clauses'][0]['id']
    record = module.refresh_rule(record, b'- Different policy.\n', {cid: {'retire': True}})
    directory = world.root / 'instructions/rules'; directory.mkdir()
    sidecar = directory / (record['id'][5:] + '.json'); sidecar.write_bytes(module.manifest_bytes(record))
    # Reverting to retained text revives that revision's bindings, without rewriting its history.
    path.write_bytes(marked(record['id'], original))
    assert invoke(world, 'refresh').returncode == 0
    path.write_bytes(marked(record['id'], original.replace(b'Use ', b'Always use ')))
    result = invoke(world, 'refresh')
    assert result.returncode == 0, result.stderr
    actual = json.loads(sidecar.read_bytes())
    current = next(r for r in actual['revisions'] if r['sha256'] == module.digest(original.replace(b'Use ', b'Always use ')))
    assert [c['id'] for c in current['clauses']] == [cid]
    assert all(old in actual['revisions'] for old in record['revisions'])


def correction_event(record, ident, target, dimension='authorship', action='withdraw', supersedes=()):
    owner, local = (target.split('#', 1) if '#' in target else (record['id'], target))
    assert owner == record['id']
    event = deepcopy(next(e for e in record['events'] if e['id'] == local))
    event.update(id=ident, kind='correction', predecessors=[target],
                 correction=dict(target=target, dimension=dimension, action=action,
                                 reason='Synthetic evidence corrects this component.', supersedes=list(supersedes)))
    event['claim']['authorship'].update(actor='unknown', basis='unknown', statement='Correction only; no new authorship claim.')
    event['claim']['adoption'] = dict(status='none-recovered', actor=None, target=None, evidence=[], covers_clauses=False)
    return event


@pytest.mark.parametrize('case', ['valid', 'restore', 'adoption', 'missing-payload', 'ordinary-payload',
    'extra-key', 'bad-dimension', 'bad-action', 'empty-reason', 'blank-reason', 'empty-evidence',
    'positive-author', 'author-basis', 'positive-adoption', 'adoption-actor', 'adoption-target',
    'adoption-evidence', 'adoption-coverage'])
def test_correction_payload_contract(world, case):
    module = load_assembler(world)
    r = json.loads((ROOT / 'tools/fixtures/rule-provenance/reaffirmed.json').read_bytes())
    c = correction_event(r, 'c1', 'event-1'); r['events'].append(c)
    if case == 'restore': c['correction']['action'] = 'restore'
    elif case == 'adoption': c['correction']['dimension'] = 'adoption'
    elif case == 'missing-payload': del c['correction']
    elif case == 'ordinary-payload': c['kind'] = 'appearance'
    elif case == 'extra-key': c['correction']['extra'] = True
    elif case == 'bad-dimension': c['correction']['dimension'] = 'purpose'
    elif case == 'bad-action': c['correction']['action'] = 'replace'
    elif case == 'empty-reason': c['correction']['reason'] = ''
    elif case == 'blank-reason': c['correction']['reason'] = '   '
    elif case == 'empty-evidence': c['evidence'] = []
    elif case == 'positive-author': c['claim']['authorship']['actor'] = 'agent'
    elif case == 'author-basis': c['claim']['authorship']['basis'] = 'observed'
    elif case == 'positive-adoption': c['claim']['adoption']['status'] = 'inferred-only'
    elif case == 'adoption-actor': c['claim']['adoption']['actor'] = 'human'
    elif case == 'adoption-target': c['claim']['adoption']['target'] = deepcopy(c['subject'])
    elif case == 'adoption-evidence': c['claim']['adoption']['evidence'] = ['source-1']
    elif case == 'adoption-coverage': c['claim']['adoption']['covers_clauses'] = True
    if case in ('valid', 'restore', 'adoption'): module.validate_rule(r)
    else:
        with pytest.raises(ValueError): module.validate_rule(r)


@pytest.mark.parametrize('case', ['local', 'qualified', 'separator', 'unavailable', 'missing-target',
    'foreign-target', 'correction-target', 'subject', 'historical-subject', 'predecessor',
    'duplicate-predecessor', 'duplicate-supersedes', 'missing-supersedes', 'foreign-supersedes',
    'self', 'cycle', 'cross-dimension', 'cross-target', 'missing-source'])
def test_correction_reference_validation(world, case):
    module = load_assembler(world)
    name = 'historical-excerpt' if case == 'historical-subject' else 'reaffirmed'
    r = json.loads((ROOT / f'tools/fixtures/rule-provenance/{name}.json').read_bytes())
    target = 'event-1'
    if case == 'separator':
        r['events'][0]['id'] = RULE_B + '#origin'
        target = RULE_A + '#' + r['events'][0]['id']
    c1 = correction_event(r, 'c1', target); r['events'].append(c1)
    c2 = correction_event(r, 'c2', target, action='restore', supersedes=['c1']); r['events'].append(c2)
    if case == 'qualified':
        c2['correction']['target'] = RULE_A + '#' + target
        c2['predecessors'] = [RULE_A + '#' + target]
        c2['correction']['supersedes'] = [RULE_A + '#c1']
    elif case == 'unavailable': r['sources'][0]['access'] = 'unavailable'
    elif case == 'missing-target': c2['correction']['target'] = 'missing'
    elif case == 'foreign-target': c2['correction']['target'] = RULE_B + '#event-1'
    elif case == 'correction-target': c2['correction']['target'] = 'c1'; c2['predecessors'] = ['c1']
    elif case == 'subject': c2['subject'] = dict(binding='revision', id=r['revisions'][0]['clauses'][0]['id'], sha256=r['revisions'][0]['clauses'][0]['sha256'])
    elif case == 'historical-subject': c2['subject']['excerpt_sha256'] = '9' * 64
    elif case == 'predecessor': c2['predecessors'] = []
    elif case == 'duplicate-predecessor': c2['predecessors'] = [target, RULE_A + '#' + target]
    elif case == 'duplicate-supersedes': c2['correction']['supersedes'] = ['c1', RULE_A + '#c1']
    elif case == 'missing-supersedes': c2['correction']['supersedes'] = ['missing']
    elif case == 'foreign-supersedes': c2['correction']['supersedes'] = [RULE_B + '#c1']
    elif case == 'self': c2['correction']['supersedes'] = ['c2']
    elif case == 'cycle': c1['correction']['supersedes'] = ['c2']
    elif case == 'cross-dimension': c2['correction']['dimension'] = 'adoption'
    elif case == 'cross-target':
        other = deepcopy(r['events'][0]); other['id'] = 'other'; r['events'].append(other)
        c2['correction']['target'] = 'other'; c2['predecessors'] = ['other']
    elif case == 'missing-source': c2['evidence'] = ['missing']
    r['events'].reverse()  # Forward references must not depend on event-array order.
    if case in ('local', 'qualified', 'separator', 'unavailable'): module.validate_rule(r)
    else:
        with pytest.raises(ValueError): module.validate_rule(r)


@pytest.mark.parametrize('verdict', ['accepted', 'rejected', 'authorized-scope'])
def test_correction_selected_set_and_approval(world, verdict):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    fixture = json.loads((ROOT / 'tools/fixtures/rule-provenance/reaffirmed.json').read_bytes())
    r['sources'], r['events'] = fixture['sources'], fixture['events']
    r['events'].append(correction_event(r, 'c1', 'event-1'))
    r['events'].append(correction_event(r, 'c2', 'event-1', supersedes=[RULE_A + '#c1']))
    first = assessment(r, ctx); second = assessment(r, ctx, ident='a2'); second['supersedes'] = [RULE_A + '#a1']
    approval = assessment(r, ctx, 'approval', 'approval'); approval['result']['verdict'] = verdict
    if verdict == 'authorized-scope': approval['result']['target'] = dict(binding='scope', reference='task:fixture', revision=None, scope='Named task only.')
    r['assessments'] = [first, second, approval]
    module.validate_rule_set({r['id']: r}, scans, {})


def installed_correction_record(world):
    module = load_assembler(world)
    catalog = (world.root / 'instructions/assembly.toml').read_text()
    source = authoring_world(world)
    projects = next(b for b in catalog.split('\n[[fragments]]\n')[1:] if tomllib.loads('[[fragments]]\n' + b)['fragments'][0]['id'] == 'projects')
    catalog_path = world.root / 'instructions/assembly.toml'
    catalog_path.write_text(catalog_path.read_text() + '\n[[fragments]]\n' + projects)
    r = json.loads((ROOT / 'tools/fixtures/rule-provenance/reaffirmed.json').read_bytes())
    source.write_bytes(b'## Rules\n\n' + marked(r['id'], r['revisions'][0]['text'].encode()))
    path = world.root / module.record_path(r['id']); path.parent.mkdir()
    path.write_bytes(module.manifest_bytes(r))
    git(world.root, 'add', 'instructions')
    git(world.root, 'commit', '-q', '-m', 'test: prepare correction fixture')
    commit_pair(world)
    return module, r, path


def test_staged_correction_validation(world):
    module, r, path = installed_correction_record(world)
    before = outputs(world)
    r['events'].append(correction_event(r, 'c1', 'event-1'))
    valid = module.manifest_bytes(r)
    r['events'][-1]['evidence'] = ['missing']
    path.write_bytes(module.manifest_bytes(r)); git(world.root, 'add', str(path))
    path.write_bytes(valid)
    assert build(world, 'check').returncode == 1
    assert outputs(world) == before
    git(world.root, 'add', str(path))
    assert build(world, 'check').returncode == 0
    path.write_text('invalid disk bytes')
    assert build(world, 'check').returncode == 0


def test_correction_only_sidecar_preserves_delivery(world):
    module, r, path = installed_correction_record(world)
    before = outputs(world)
    _, scans = module.local_scans(world.root)
    subjects = module.current_subjects(module.read_rule_set(world.root), scans)
    assert set(subjects) == {RULE_A, r['revisions'][0]['clauses'][0]['id']}
    r['events'].append(correction_event(r, 'c1', 'event-1'))
    path.write_bytes(module.manifest_bytes(r)); git(world.root, 'add', str(path))
    assert build(world, 'check').returncode == 0
    assert build(world).returncode == 0
    assert outputs(world) == before
    _, scans = module.local_scans(world.root)
    assert module.current_subjects(module.read_rule_set(world.root), scans) == subjects


def correction_world(module):
    r, scans, ctx = judgment_world(module)
    fixture = json.loads((ROOT / 'tools/fixtures/rule-provenance/reaffirmed.json').read_bytes())
    r['sources'] = fixture['sources']
    author = deepcopy(fixture['events'][0]); author.update(id='origin-1', kind='proposal')
    author['claim']['authorship'].update(actor='agent', basis='observed', role='wording', statement='Synthetic observed agent wording.')
    author['claim']['evidence_quality'][0]['quality'] = 'originating-request/proposal'
    author['claim']['adoption'] = dict(status='none-recovered', actor=None, target=None, evidence=[], covers_clauses=False)
    adoption = deepcopy(fixture['events'][0]); adoption['id'] = 'adoption-1'
    adoption['claim']['adoption']['covers_clauses'] = False
    r['events'] = [author, adoption]
    return r, scans, ctx


def correction_report(module, r, scans, ctx):
    report = module.assess_rules({r['id']: r}, [ctx], scans)
    history = next(h for h in report['history'] if h['id'] == r['id'])
    subjects = {s['subject']: s for s in history['subjects']}
    return report, history, subjects


def test_correction_authorship_withdrawal(world):
    module = load_assembler(world); r, scans, ctx = correction_world(module)
    r['events'].append(correction_event(r, 'withdraw-origin', 'origin-1'))
    before = deepcopy(r)
    report, history, subjects = correction_report(module, r, scans, ctx)
    assert subjects[RULE_A] == dict(subject=RULE_A, historic_authorship='unknown', current_adoption=True, origin='reaffirmed-current')
    rows = {e['event']: e for e in history['event_contributions']}
    assert rows['origin-1']['authorship'] == dict(state='withdrawn', corrections=[RULE_A + '#withdraw-origin'], tips=[RULE_A + '#withdraw-origin'])
    assert rows['origin-1']['adoption'] == dict(state='active', corrections=[], tips=[])
    assert 'unknown-origin' not in finding_kinds(report)
    assert history['events'] == before['events'] and history['sources'] == before['sources']
    assert r == before


def test_correction_adoption_withdrawal(world):
    module = load_assembler(world); r, scans, ctx = correction_world(module)
    r['events'].append(correction_event(r, 'withdraw-adoption', 'adoption-1', 'adoption'))
    report, _, subjects = correction_report(module, r, scans, ctx)
    assert subjects[RULE_A]['historic_authorship'] == 'recorded'
    assert subjects[RULE_A]['current_adoption'] is False
    assert 'unknown-origin' in finding_kinds(report)
    other = deepcopy(r['events'][1]); other['id'] = 'adoption-2'; r['events'].append(other)
    report, _, subjects = correction_report(module, r, scans, ctx)
    assert subjects[RULE_A]['current_adoption'] is True
    assert 'unknown-origin' not in finding_kinds(report)


@pytest.mark.parametrize('dimension,event_id,other_id', [('authorship', 'origin-1', 'origin-2'), ('adoption', 'adoption-1', 'adoption-2')])
def test_correction_shared_source_isolation(world, dimension, event_id, other_id):
    module = load_assembler(world); r, scans, ctx = correction_world(module)
    other = deepcopy(next(e for e in r['events'] if e['id'] == event_id)); other['id'] = other_id
    r['events'].append(other)
    r['events'].append(correction_event(r, 'withdraw-first', event_id, dimension))
    before = deepcopy(r)
    _, history, subjects = correction_report(module, r, scans, ctx)
    rows = {e['event']: e for e in history['event_contributions']}
    assert rows[event_id][dimension]['state'] == 'withdrawn'
    assert rows[other_id][dimension] == dict(state='active', corrections=[], tips=[])
    assert subjects[RULE_A]['historic_authorship'] == 'recorded' and subjects[RULE_A]['current_adoption'] is True
    assert r == before and history['sources'] == before['sources']


@pytest.mark.parametrize('covers', [False, True])
def test_correction_clause_isolation(world, covers):
    module = load_assembler(world); r, scans, ctx = correction_world(module)
    clause = clause_record(module)['revisions'][0]['clauses'][0]
    sibling = dict(id='clause:' + 'd' * 32, text='Use', offset=2, sha256=module.digest(b'Use'), parent_sha256=r['revisions'][0]['sha256'], overlaps=[])
    r['revisions'][0]['clauses'] = [clause, sibling]
    r['events'][0]['subject'] = dict(binding='revision', id=clause['id'], sha256=clause['sha256'])
    r['events'][1]['claim']['adoption']['covers_clauses'] = covers
    r['events'].append(correction_event(r, 'withdraw-clause', 'origin-1'))
    _, _, subjects = correction_report(module, r, scans, ctx)
    assert set(subjects) == {RULE_A, clause['id'], sibling['id']}
    assert all(s['historic_authorship'] == 'unknown' for s in subjects.values())
    assert subjects[RULE_A]['current_adoption'] is True
    assert subjects[clause['id']]['current_adoption'] is covers
    assert subjects[sibling['id']]['current_adoption'] is covers


@pytest.mark.parametrize('actions,expected,tips', [([], 'active', []),
    ([('a', 'withdraw', [])], 'withdrawn', ['a']), ([('a', 'restore', [])], 'active', ['a']),
    ([('a', 'withdraw', []), ('b', 'withdraw', [])], 'withdrawn', ['a', 'b']),
    ([('a', 'restore', []), ('b', 'restore', [])], 'active', ['a', 'b']),
    ([('a', 'withdraw', []), ('b', 'restore', [])], 'conflicted', ['a', 'b']),
    ([('a', 'withdraw', []), ('b', 'restore', ['a']), ('c', 'withdraw', ['b'])], 'withdrawn', ['c'])])
@pytest.mark.parametrize('reverse', [False, True])
def test_correction_tip_table(world, actions, expected, tips, reverse):
    module = load_assembler(world); r, scans, ctx = correction_world(module)
    for n, (ident, action, supersedes) in enumerate(actions):
        e = correction_event(r, ident, 'origin-1', action=action, supersedes=supersedes)
        e['recorded_at'] = f'2026-10-{20-n:02d}T00:00:00Z'  # The later correction has an older timestamp.
        r['events'].append(e)
    if reverse: r['events'].reverse()
    before = deepcopy(r)
    _, history, subjects = correction_report(module, r, scans, ctx)
    rows = module.event_contributions(r)
    assert rows['origin-1']['authorship'] == dict(state=expected, corrections=sorted(RULE_A + '#' + a[0] for a in actions), tips=[RULE_A + '#' + t for t in tips])
    assert list(rows) == ['adoption-1', 'origin-1']
    assert [e['event'] for e in history['event_contributions']] == list(rows)
    assert subjects[RULE_A]['historic_authorship'] == ('recorded' if expected == 'active' else 'unknown')
    assert subjects[RULE_A]['current_adoption'] is True
    assert r == before


@pytest.mark.parametrize('action,expected', [('restore', 'active'), ('withdraw', 'conflicted')])
def test_correction_partial_resolution(world, action, expected):
    module = load_assembler(world); r, scans, ctx = correction_world(module)
    for ident, mode, supers in [('a', 'withdraw', []), ('b', 'restore', []), ('c', action, [RULE_A + '#a'])]:
        r['events'].append(correction_event(r, ident, 'origin-1', action=mode, supersedes=supers))
    correction_report(module, r, scans, ctx)
    assert module.event_contributions(r)['origin-1']['authorship']['state'] == expected
    assert module.event_contributions(r)['origin-1']['authorship']['tips'] == [RULE_A + '#b', RULE_A + '#c']
    r['events'].append(correction_event(r, 'd', 'origin-1', supersedes=['b', 'c']))
    correction_report(module, r, scans, ctx)
    assert module.event_contributions(r)['origin-1']['authorship'] == dict(state='withdrawn', corrections=[RULE_A + '#' + c for c in 'abcd'], tips=[RULE_A + '#d'])


@pytest.mark.parametrize('case', ['agent', 'scope', 'inferred', 'old-hash', 'quality', 'unknown'])
def test_correction_restore_qualifications(world, case):
    module = load_assembler(world); r, scans, ctx = correction_world(module)
    author, adoption = r['events']
    dimension, target = ('authorship', 'origin-1') if case in ('quality', 'unknown') else ('adoption', 'adoption-1')
    if case == 'agent': adoption['claim']['adoption']['actor'] = 'agent'
    elif case == 'scope': adoption['claim']['adoption']['target'] = dict(binding='scope', reference='task:fixture', revision=None, scope='Scope only.')
    elif case == 'inferred': adoption['claim']['adoption']['status'] = 'inferred-only'
    elif case == 'quality': author['claim']['evidence_quality'][0]['quality'] = 'first-known-appearance'
    elif case == 'unknown': author['claim']['authorship'].update(actor='unknown', basis='unknown')
    elif case == 'old-hash':
        text = b'- Use clear conventional commits.\n'
        r = module.refresh_rule(r, text, {})
        scans = {'core': module.scan_rules(marked(RULE_A, text))}
        ctx['instructions'][0]['sha256'] = module.digest(text)
    r['events'].append(correction_event(r, 'withdraw', target, dimension))
    r['events'].append(correction_event(r, 'restore', target, dimension, 'restore', ['withdraw']))
    _, _, subjects = correction_report(module, r, scans, ctx)
    assert module.event_contributions(r)[target][dimension]['state'] == 'active'
    if dimension == 'authorship': assert subjects[RULE_A]['historic_authorship'] == 'unknown'
    else: assert subjects[RULE_A]['current_adoption'] is False


def test_correction_ordinary_history(world):
    module = load_assembler(world); r, scans, ctx = correction_world(module)
    _, history, subjects = correction_report(module, r, scans, ctx)
    assert subjects[RULE_A] == dict(subject=RULE_A, historic_authorship='recorded', current_adoption=True, origin='recorded')
    assert all(e[d] == dict(state='active', corrections=[], tips=[]) for e in history['event_contributions'] for d in ('authorship', 'adoption'))
    r['events'] = [r['events'][1]]
    _, history, subjects = correction_report(module, r, scans, ctx)
    assert subjects[RULE_A]['historic_authorship'] == 'unknown'
    assert subjects[RULE_A]['origin'] == 'reaffirmed-current'


def add_correction_conflict(r, target='origin-1', dimension='authorship', prefix='conflict'):
    for action in ('withdraw', 'restore'):
        r['events'].append(correction_event(r, prefix + '-' + action, target, dimension, action))


@pytest.mark.parametrize('binding', ['current', 'historical-clause', 'retired'])
@pytest.mark.parametrize('reverse', [False, True])
def test_correction_warning_dimensions(world, binding, reverse):
    module = load_assembler(world); r, scans, ctx = correction_world(module)
    clause = clause_record(module)['revisions'][0]['clauses'][0]
    if binding == 'current':
        r['revisions'][0]['clauses'] = [clause]
        r['events'][0]['subject'] = dict(binding='revision', id=clause['id'], sha256=clause['sha256'])
    else:
        historical = json.loads((ROOT / 'tools/fixtures/rule-provenance/historical-excerpt.json').read_bytes())['events'][0]['subject']
        historical['id'] = clause['id']; r['events'][0]['subject'] = historical
    if binding == 'retired': r['state'] = 'retired'; scans = {}
    independent = deepcopy(r['events'][1]); independent['id'] = 'independent-adoption'; r['events'].append(independent)
    add_correction_conflict(r)
    add_correction_conflict(r, 'adoption-1', 'adoption', 'adoption-conflict')
    if reverse: r['events'].reverse()
    before = deepcopy(r)
    other = deepcopy(ctx); other['name'] = 'codex'
    report = module.assess_rules({RULE_A: r}, [ctx, other], scans)
    groups = [f for f in report['findings'] if f['kind'] == 'conflicting-correction']
    assert len(groups) == 2 and {g['context'] for g in groups} == {'claude', 'codex'}
    for group in groups:
        assert group['subject'] == RULE_A
        assert not {'dimension', 'target_event', 'bound_subject', 'corrections', 'tips'} & group.keys()
        assert group['sha256'] == (None if binding == 'retired' else r['revisions'][0]['sha256'])
        assert group['differences'] == ['adoption', 'authorship']
        assert group['reason'].count('adoption') == group['reason'].count('authorship') == 1
        assert group['evidence'] == [RULE_A + '#source-1']
        assert len(group['details']) == 2 and len(group['clauses']) == 1
        by_dim = {d['dimension']: d for d in group['details']}
        d = by_dim['authorship']
        assert d['subject'] == clause['id'] and d['target_event'] == RULE_A + '#origin-1'
        assert d['bound_subject'] == next(e for e in before['events'] if e['id'] == 'origin-1')['subject']
        assert d['sha256'] == (clause['sha256'] if binding == 'current' else None)
        assert d['tips'] == [RULE_A + '#conflict-restore', RULE_A + '#conflict-withdraw']
        assert d['corrections'] == d['tips']
        assert by_dim['adoption']['bound_subject']['sha256'] == r['revisions'][0]['sha256']
    assert r == before


def test_correction_cli_history(world):
    module, _, path = installed_correction_record(world)
    r, _, _ = correction_world(module)
    add_correction_conflict(r)
    r['events'].append(correction_event(r, 'withdraw-adoption', 'adoption-1', 'adoption'))
    r['events'].append(correction_event(r, 'restore-adoption', 'adoption-1', 'adoption', 'restore', ['withdraw-adoption']))
    path.write_bytes(module.manifest_bytes(r))
    result = invoke(world, 'provenance', '--json')
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    kinds = {f['kind'] for f in report['findings'] if f['subject'] == RULE_A}
    assert 'conflicting-correction' in kinds and 'unknown-origin' not in kinds
    history = next(h for h in report['history'] if h['id'] == RULE_A)
    assert history['subjects'][0]['historic_authorship'] == 'unknown'
    assert history['subjects'][0]['current_adoption'] is True
    assert history['events'] == r['events'] and history['sources'] == r['sources']
    rows = {e['event']: e for e in history['event_contributions']}
    assert rows['origin-1']['authorship']['state'] == 'conflicted'
    assert rows['adoption-1']['adoption']['state'] == 'active'
    filtered = invoke(world, 'provenance', '--warning', 'conflicting-correction', '--json')
    assert filtered.returncode == 0, filtered.stderr
    data = json.loads(filtered.stdout)
    assert finding_kinds(data) == {'conflicting-correction'} and data['history'] == report['history']
    human = invoke(world, 'provenance', '--warning', 'conflicting-correction')
    assert human.returncode == 0, human.stderr
    text = human.stdout.decode()
    assert 'authorship: conflicted' in text and 'adoption: active' in text
    assert RULE_A + '#conflict-withdraw' in text and RULE_A + '#restore-adoption' in text
    r['events'].append(correction_event(r, 'final-withdrawal', 'adoption-1', 'adoption', supersedes=['restore-adoption']))
    path.write_bytes(module.manifest_bytes(r))
    text = invoke(world, 'provenance').stdout.decode()
    assert 'adoption: withdrawn' in text and RULE_A + '#final-withdrawal' in text


def test_correction_warning_output(world):
    module = load_assembler(world)
    records, raw = {}, b'## Rules\n\n'
    for n in range(7):
        r, _, _ = correction_world(module); r['id'] = f'rule:{n:032x}'
        for e in r['events']:
            e['subject']['id'] = r['id']
            if e['claim']['adoption']['target']: e['claim']['adoption']['target']['id'] = r['id']
        add_correction_conflict(r)
        records[r['id']] = r; raw += marked(r['id'], r['revisions'][0]['text'].encode())
    scans = {'core': module.scan_rules(raw)}
    def conflicts():
        report = module.assess_rules(records, [], scans)
        report['findings'] = [f for f in report['findings'] if f['kind'] == 'conflicting-correction']
        return report
    before = conflicts()
    assert len(before['findings']) == 7
    quiet = module.warning_summary(before, before, set())
    assert 'rule:' not in quiet
    changed = module.warning_summary(before, before, set(records))
    assert len([l for l in changed.splitlines() if 'rule:' in l]) == 5
    assert '2 details omitted' in changed
    for r in records.values(): add_correction_conflict(r, 'adoption-1', 'adoption', 'adopt')
    after = conflicts()
    worse = module.warning_summary(after, before, set())
    assert 'rule:' in worse and 'adoption' in worse
    for r in records.values(): r['impact']['tier'] = 'low'
    low = conflicts()
    assert 'rule:' not in module.warning_summary(low, dict(before, findings=[]), set())
    assert 'rule:' in module.warning_summary(low, low, set(records))


def test_profile_fallback_names_resolver_root(world):
    """Delivered current policy must identify the usable CLI without relying on PATH."""
    module = load_assembler(world)
    content = module.scan_rules((ROOT / 'instructions/fragments/profiles.md').read_bytes())['rendered']
    rule = 'rule:' + hashlib.md5(b'profiles').hexdigest()
    (world.root / 'instructions/fragments/profiles.md').write_bytes(marked(rule, content))
    record = module.new_rule_record(rule, 'profiles', content)
    (world.root / 'instructions/rules' / (rule[5:] + '.json')).write_bytes(module.manifest_bytes(record))
    result = build(world, 'render')
    assert result.returncode == 0, result.stderr
    text = result.stdout.decode()
    assert 'results[0].root' in text, 'fallback must identify the resolver root field'
    assert 'bin/lore profile session' in text, 'fallback must name the explicit launcher'
    assert 'ops-profile session' not in text
