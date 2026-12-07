"""Generation lookup pairs the rules with the home file the session loaded."""
import json
import shutil
import subprocess
import sys

from lore.context._corpus import APPLICABILITY
from lore.context._homes import write_homes

from .conftest import ROOT, _git_env, git, git_repo
from .test_homes import CONTEXT, FILE, MANIFEST, RAW, example


def tools_env(tmp_path, root):
    home, binaries = tmp_path / 'home', tmp_path / 'bin'
    home.mkdir()
    binaries.mkdir()
    for name in ('git', 'python3'):
        (binaries / name).symlink_to(shutil.which(name))
    tasks = binaries / 'tasks'
    entry = {'kind': 'detached', 'config': str(root / 'config.toml'),
             'records': str(root), 'checkout': str(root)}
    resolved = {'results': [{'status': 'resolved', 'prefix': 'lore', 'root': str(root),
                             'entry': entry}], 'warnings': []}
    tasks.write_text(
        f'#!{sys.executable}\nimport sys\n'
        f'if sys.argv[1:] == ["resolve", "lore", "--json"]:\n    print({json.dumps(resolved)!r})\n'
        'elif sys.argv[1] == "where":\n    print(\'{"project":null}\')\n'
        'else:\n    sys.exit(1)\n'
    )
    tasks.chmod(0o755)
    env = _git_env(home)
    env.update(PATH=str(binaries), XDG_CONFIG_HOME=str(home / '.config'))
    return env


def lookup(root, env, *args):
    return subprocess.run([sys.executable, str(ROOT / 'bin/lore'), 'context', 'checkout-rules',
                           '--path', str(root), *args], cwd=root, env=env, capture_output=True, text=True)


def test_generation_survives_a_rule_moving_back_into_the_home(tmp_path):
    root = git_repo(tmp_path / 'repo', *example())
    (root / CONTEXT).parent.mkdir()
    (root / CONTEXT).write_bytes(RAW)
    env = tools_env(tmp_path, root)

    write_homes(root)
    git(root, 'add', '-A', env=env)
    git(root, 'commit', '-qm', 'generation A', env=env)
    gen_a = json.loads((root / MANIFEST).read_bytes())['generation']
    assert 'A moved to the hook' not in (root / FILE).read_text()

    (root / APPLICABILITY).write_text('')
    write_homes(root)
    git(root, 'add', '-A', env=env)
    git(root, 'commit', '-qm', 'generation B', env=env)
    gen_b = json.loads((root / MANIFEST).read_bytes())['generation']
    assert gen_a != gen_b
    assert 'A moved to the hook' in (root / FILE).read_text()

    older = lookup(root, env, '--generation', gen_a)
    assert older.returncode == 0, older.stderr
    assert gen_a in older.stdout and '- A moved to the hook\n' in older.stdout

    current = lookup(root, env, '--generation', gen_b)
    assert current.returncode == 0, current.stderr
    assert gen_b in current.stdout and '- A moved to the hook\n' not in current.stdout

    record = lookup(root, env, '--generation', gen_a, '--json')
    assert record.returncode == 0, record.stderr
    data = json.loads(record.stdout)
    assert data['served_generation'] == gen_a
    assert data['facts']['target.project']['value'] is None
    assert len(data['rules']) == 1 and data['rules'][0]['decision'] == 'include'

    for args, status in [(('--generation', 'f' * 16), 2), (('--generation', 'invalid'), 1),
                         (('--home', '../claude'), 1)]:
        result = lookup(root, env, *args)
        assert result.returncode == status
        if status == 2:
            assert f'`{root}/instructions/AGENTS.md`' in result.stdout
            assert 'Checkout rules unavailable' in result.stdout


def test_unresolvable_registered_root_fails_before_lookup(tmp_path):
    env = tools_env(tmp_path, tmp_path / 'missing')
    run = lookup(tmp_path, env)
    assert run.returncode == 1
    assert 'lore context:' in run.stderr and 'registered lore root' in run.stderr
    assert not run.stdout
