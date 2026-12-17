"""Shared assembly test world, isolated Git runner, and rule-fixture builders."""
import hashlib
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tomllib
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'src') not in sys.path:
    sys.path.insert(0, str(ROOT / 'src'))
from lore import _projects  # noqa: E402

IDS = ['core', 'refactoring', 'git', 'profiles', 'design-docs', 'communication',
       'decisions', 'processes', 'tests', 'shell', 'outcome-notes', 'trials', 'feedback', 'projects']
# Fixture repositories ignore the host's global and system Git config and its hooks.
HERMETIC_GIT = {'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'}


def isolated_env(home, **extra):
    """A fixture subprocess's environment, built key by key: the host's PATH, a HOME the
    test owns and hermetic Git, never the inherited environment or a copy of it."""
    return {'PATH': os.environ['PATH'], 'HOME': str(home), **HERMETIC_GIT, **extra}


GIT_ENV: dict[str, str]  # bound per test by conftest.home; unbound outside a test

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
    baseline = (ROOT / 'tests/fixtures/instruction-assembly/baseline.md').read_bytes()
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
    shutil.copytree(ROOT / 'tests/fixtures/instruction-assembly', root / 'tests/fixtures/instruction-assembly')
    (root / 'bin').mkdir()
    if (ROOT / 'bin/assemble-instructions').exists():
        shutil.copy(ROOT / 'bin/assemble-instructions', root / 'bin/assemble-instructions')
    (root / 'scripts').mkdir()
    driver = ROOT / 'scripts/instruction-assembly-proof-driver.py'
    if driver.exists():
        shutil.copy(driver, root / 'scripts/instruction-assembly-proof-driver.py')
    module = load_assembler(SimpleNamespace(root=root))
    directory = root / 'instructions/rules'; directory.mkdir()
    for fragment in catalog['fragments']:
        if fragment['owner'] != 'lore' or 'generated' in fragment: continue
        source = root / fragment['source']; original = source.read_bytes()
        rid = 'rule:' + hashlib.md5(fragment['id'].encode()).hexdigest()
        source.write_bytes(marked(rid, original))
        record = module.new_rule_record(rid, fragment['id'], original)
        (directory / (rid[5:] + '.json')).write_bytes(module.manifest_bytes(record))
    initial = (root / 'tests/fixtures/instruction-assembly/initial.md').read_bytes()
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


def outputs(world):
    return tuple((world.root / path).read_bytes() for path in
                 ('instructions/AGENTS.md', 'instructions/AGENTS.manifest.json'))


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


def commit_pair(world):
    assert build(world).returncode == 0
    git(world.root, 'add', '.')
    git(world.root, 'commit', '-q', '-m', 'test: commit assembled pair')


# Rule provenance: byte boundaries, honest unknowns and immutable subject bindings.
RULE_A = 'rule:' + 'a' * 32
RULE_B = 'rule:' + 'b' * 32
CLAUSE_A = 'clause:' + 'c' * 32


def marked(rule_id, content):
    return f'<!-- {rule_id} begin -->\n'.encode() + content + f'<!-- {rule_id} end -->\n'.encode()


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


def clause_record(module):
    return json.loads((ROOT / 'tests/fixtures/rule-provenance/compound.json').read_bytes())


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
