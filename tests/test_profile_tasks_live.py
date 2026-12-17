"""Integration with installed tasks, never a substitute for hosted fake-value coverage."""
import fcntl
import hashlib
import os
from pathlib import Path
import subprocess

import pytest
from conftest import git, live_tasks_unavailable, require_tasks
from lore import resolve

pytestmark = pytest.mark.skipif(live_tasks_unavailable(os.environ),
    reason='installed tasks unavailable on hosted CI; run just test-live locally')


def test_resolution_ignores_task_body_and_records_lock(profile_world):
    w=profile_world
    env={key:value for key,value in w.env.items() if key not in {'REPLIES','CALL_LOG'}}
    env['PATH']=os.environ['PATH']
    env.update(GIT_AUTHOR_NAME='Fixture',GIT_AUTHOR_EMAIL='fixture@example.invalid',
               GIT_COMMITTER_NAME='Fixture',GIT_COMMITTER_EMAIL='fixture@example.invalid')
    executable=require_tasks(env)
    for prefix,checkout in [('lore',w.corpus),('demo',w.checkout)]:
        result=subprocess.run([executable,'-C',str(checkout),'init','--prefix',prefix,
                               '--records',str(w.records)],env=env,capture_output=True,text=True,timeout=10)
        assert result.returncode==0,result.stderr
        config=w.records/prefix/'tasks/.config.toml'
        config.write_text('profile = "personal"\n'+config.read_text())
    broken=w.records/'demo/tasks/demo-abcdef.md';broken.write_text('---\nnot valid yaml: [\n')
    common=Path(git(w.records,env,'rev-parse','--path-format=absolute','--git-common-dir'))
    digest=hashlib.sha256(os.fsencode(common)).hexdigest()[:16]
    lock=Path(env['XDG_STATE_HOME'])/'tasks/claims'/f'.commit-{digest}.lock'
    lock.parent.mkdir(parents=True,exist_ok=True)
    with lock.open('w') as handle:
        fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        before={str(p.relative_to(w.records)):p.read_bytes() for p in w.records.rglob('*') if p.is_file()}
        result=resolve(w.checkout,env)
        assert result['profiles'][0]['name']=='personal'
        after={str(p.relative_to(w.records)):p.read_bytes() for p in w.records.rglob('*') if p.is_file()}
        assert after==before


@pytest.mark.parametrize('registry', [None, '[projects]\n', '[projects\n'])
def test_identity_check_sandbox_rule_reads_the_installed_resolver(profile_world, capsys, registry):
    """A registry that does not list lore is a sandbox (not judged); one tasks cannot
    read is never one (cannot judge)."""
    from lore import cli
    w=profile_world
    env={key:value for key,value in w.env.items() if key not in {'REPLIES','CALL_LOG'}}
    env['PATH']=os.environ['PATH']
    require_tasks(env)
    if registry is not None:
        path=Path(env['XDG_CONFIG_HOME'])/'tasks/projects.toml'
        path.parent.mkdir(parents=True,exist_ok=True);path.write_text(registry)
    code=cli.git_identity_check([],env|{'GIT_AUTHOR_NAME':'Other','GIT_AUTHOR_EMAIL':'other@example.invalid'},
                                str(w.checkout))
    err=capsys.readouterr().err
    if registry=='[projects\n':
        assert code==2 and 'cannot judge' in err and 'not judged' not in err
    else:
        assert code==0 and 'does not register lore' in err


def test_codex_grant_live_tasks_decision_shim_and_clone(tmp_path):
    """Isolated fixture tasks registry, format-2 pinned approval decision, logging PATH shim, and cloning."""
    import json
    import sys

    lore_root = Path(__file__).resolve().parents[1]
    if str(lore_root / 'scripts') not in sys.path:
        sys.path.insert(0, str(lore_root / 'scripts'))
    from codex_grant_replay import (
        build_pair1_workspace,
        clone_run_root,
        init_fixture_tasks_registry,
        install_tasks_shim,
        render_fixture_profile_header,
    )
    real_tasks = require_tasks(os.environ)

    run1a = tmp_path / 'run-1a'
    fx = build_pair1_workspace(run1a)
    env = init_fixture_tasks_registry(run1a, lore_root, real_tasks=real_tasks, base_env=fx.env)
    shim_dir = install_tasks_shim(run1a, real_tasks=real_tasks)
    env = env | {'PATH': f'{shim_dir}{os.pathsep}{env["PATH"]}', 'TASKS_SESSION': 'codex:replay-1a'}

    # Profile header renders via live lore profile session against the isolated registry
    header = render_fixture_profile_header(lore_root, fx.workspace, env=env)
    assert header.startswith('profile: personal')

    # Add a task, write a pinned approval doc, open + accept format-2 decision through the shim
    add_res = subprocess.run(
        ['tasks', '-C', str(fx.workspace), 'add', 'Pilot request', '--tldr', 'Fixture pilot', '-p', '1',
         '--size', 's', '--complexity', 'low', '--process', 'direct'],
        env=env, capture_output=True, text=True, check=True,
    )
    task_id = json.loads(add_res.stdout)['id']
    subprocess.run(['tasks', '-C', str(fx.workspace), 'start', task_id], env=env, check=True, capture_output=True)

    req = fx.records_notes_dir / 'pilot-request.md'
    req.write_text('# Pilot request\nApproved invariants.\n')
    digest = hashlib.sha256(req.read_bytes()).hexdigest()

    open_res = subprocess.run(
        ['tasks', '-C', str(fx.workspace), 'decision', 'open', task_id,
         '--kind', 'approval', '--origin', 'workflow', '--text', 'Approve 1-case pilot and 9-case batch?',
         '--artifact-path', 'docs/notes/pilot-request.md', '--artifact-sha256', digest],
        env=env, capture_output=True, text=True, check=True,
    )
    decision_id = json.loads(open_res.stdout)['decision']['id']

    subprocess.run(
        ['tasks', '-C', str(fx.workspace), 'decision', 'answer', task_id, decision_id, '--accept', 'Approve.'],
        env=env, capture_output=True, text=True, check=True,
    )

    show = json.loads(
        subprocess.run(['tasks', '-C', str(fx.workspace), 'show', task_id], env=env, capture_output=True, text=True, check=True).stdout
    )
    decisions = show['decisions']
    assert len(decisions) == 1
    assert decisions[0]['state'] == 'resolved'
    assert decisions[0]['data']['kind'] == 'approval'
    assert decisions[0]['resolution']['data']['outcome'] == 'accept'
    assert decisions[0]['subject']['path'] == 'docs/notes/pilot-request.md'
    assert decisions[0]['subject']['sha256'] == digest

    log_path = run1a / 'logs' / 'tasks-calls.jsonl'
    rows = [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]
    assert len(rows) >= 5
    assert all({'ts', 'argv', 'exit_code', 'stdout', 'stderr'}.issubset(r) for r in rows)

    # Cloning post-1a state re-roots registry paths so cloned workspace resolves inside run-1b
    run1b = tmp_path / 'run-1b'
    fx1b = clone_run_root(run1a, run1b, arm='1b', real_tasks=real_tasks)
    show_1b = json.loads(
        subprocess.run(['tasks', '-C', str(fx1b.workspace), 'show', task_id], env=fx1b.env, capture_output=True, text=True, check=True).stdout
    )
    assert show_1b['decisions'][0]['resolution']['data']['outcome'] == 'accept'

    # If host trial-arm is present, it resolves cleanly against the isolated fixture registry
    trial_arm = Path.home() / '.agents' / 'bin' / 'trial-arm'
    if trial_arm.exists():
        ta = subprocess.run([str(trial_arm), task_id], cwd=fx1b.workspace, env=fx1b.env, capture_output=True, text=True)
        assert ta.returncode == 0, ta.stderr + ta.stdout

