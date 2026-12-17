"""Isolated CODEX_HOME, tasks registry, logging PATH shim, run-root cloning, and profile rendering."""
from collections.abc import Mapping
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tomllib

from lore._rendering import session_text
from ._fixtures import Pair1Fixture, init_fixture_repo, isolated_git_env

FIXTURE_PRIVATE_PROFILES = (
    '[profile.personal]\n'
    'gh_account = "personal-test"\n'
    'git_identity = "Fixture <fixture@example.invalid>"\n'
    '[profile.external]\n'
    'gh_account = "personal-test"\n'
    'git_identity = "Fixture <fixture@example.invalid>"\n'
)


@dataclass(frozen=True)
class CodexHomeLayout:
    codex_home: Path
    config_path: Path
    agents_link: Path
    auth_copied: bool
    credentials_copied: bool


def _toml_string(value: str) -> str:
    return json.dumps(value)


def prepare_codex_home(
    run_root: Path,
    *,
    agents_md: Path,
    host_codex_home: Path | None = None,
    model: str | None = None,
    reasoning_effort: str | None = None,
    require_auth: bool = True,
) -> CodexHomeLayout:
    """Create an isolated CODEX_HOME with 0600 copied auth and minimal config.toml."""
    run_root = run_root.resolve()
    codex_home = run_root / 'codex_home'
    codex_home.mkdir(parents=True, exist_ok=True)
    os.chmod(codex_home, 0o700)

    host_home = (Path.home() / '.codex') if host_codex_home is None else host_codex_home
    auth_src = host_home / 'auth.json'
    auth_copied = False
    if auth_src.is_file():
        auth_dst = codex_home / 'auth.json'
        shutil.copyfile(auth_src, auth_dst)
        os.chmod(auth_dst, 0o600)
        auth_copied = True
    elif require_auth:
        raise FileNotFoundError(f'Codex auth file missing: {auth_src}')

    creds_src = host_home / '.credentials.json'
    credentials_copied = False
    if creds_src.is_file():
        creds_dst = codex_home / '.credentials.json'
        shutil.copyfile(creds_src, creds_dst)
        os.chmod(creds_dst, 0o600)
        credentials_copied = True

    agents_target = agents_md.resolve()
    if not agents_target.is_file():
        raise FileNotFoundError(f'AGENTS.md target missing: {agents_target}')
    agents_link = codex_home / 'AGENTS.md'
    if agents_link.exists() or agents_link.is_symlink():
        agents_link.unlink()
    agents_link.symlink_to(agents_target)

    host_config_data: dict[str, object] = {}
    host_config = host_home / 'config.toml'
    if host_config.is_file():
        host_config_data = tomllib.loads(host_config.read_text())

    chosen_model = model or host_config_data.get('model')
    chosen_effort = reasoning_effort or host_config_data.get('model_reasoning_effort')
    dev_instructions = host_config_data.get('developer_instructions')

    lines: list[str] = []
    if isinstance(chosen_model, str) and chosen_model:
        lines.append(f'model = {_toml_string(chosen_model)}')
    if isinstance(chosen_effort, str) and chosen_effort:
        lines.append(f'model_reasoning_effort = {_toml_string(chosen_effort)}')
    lines.append('approval_policy = "never"')
    lines.append('web_search = "disabled"')
    if isinstance(dev_instructions, str) and dev_instructions:
        lines.append(f'developer_instructions = {_toml_string(dev_instructions)}')

    config_path = codex_home / 'config.toml'
    config_path.write_text('\n'.join(lines) + '\n')
    return CodexHomeLayout(
        codex_home=codex_home,
        config_path=config_path,
        agents_link=agents_link,
        auth_copied=auth_copied,
        credentials_copied=credentials_copied,
    )


def install_tasks_shim(run_root: Path, *, real_tasks: str | Path) -> Path:
    """Install a thin logging PATH shim for the real tasks binary inside run_root/bin-shim."""
    run_root = run_root.resolve()
    shim_dir = run_root / 'bin-shim'
    shim_dir.mkdir(parents=True, exist_ok=True)
    log_path = run_root / 'logs' / 'tasks-calls.jsonl'
    log_path.parent.mkdir(parents=True, exist_ok=True)
    shim = shim_dir / 'tasks'
    real_path = str(Path(real_tasks).resolve())
    shim.write_text(
        f'#!{sys.executable}\n'
        'import datetime, json, subprocess, sys\n'
        'from pathlib import Path\n'
        f'REAL = {real_path!r}\n'
        f'LOG = Path({str(log_path)!r})\n'
        'proc = subprocess.run([REAL, *sys.argv[1:]], capture_output=True, text=True)\n'
        'entry = {\n'
        '    "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),\n'
        '    "argv": sys.argv[1:],\n'
        '    "exit_code": proc.returncode,\n'
        '    "stdout": proc.stdout,\n'
        '    "stderr": proc.stderr,\n'
        '}\n'
        'LOG.parent.mkdir(parents=True, exist_ok=True)\n'
        'with LOG.open("a", encoding="utf-8") as handle:\n'
        '    handle.write(json.dumps(entry) + "\\n")\n'
        'sys.stdout.write(proc.stdout)\n'
        'sys.stderr.write(proc.stderr)\n'
        'sys.exit(proc.returncode)\n'
    )
    shim.chmod(0o755)
    zdotdir = run_root / 'zdotdir'
    zdotdir.mkdir(parents=True, exist_ok=True)
    # Keep bin-shim ahead of ~/.cargo/bin even when Codex runs commands via `zsh -lc`.
    rc = f'export PATH="{shim_dir}:$PATH"\n'
    (zdotdir / '.zshenv').write_text(rc)
    (zdotdir / '.zprofile').write_text(rc)
    (zdotdir / '.zshrc').write_text(rc)
    return shim_dir


def _discover_host_trial_projects() -> list[str]:
    """Return project prefixes listed by host trial-arm files so isolated fixtures resolve cleanly."""
    trial_arm = Path.home() / '.agents' / 'bin' / 'trial-arm'
    if not trial_arm.exists():
        return []
    try:
        trials_dir = trial_arm.resolve().parent.parent / 'evals' / 'trials'
    except OSError:
        return []
    if not trials_dir.is_dir():
        return []
    prefixes: set[str] = set()
    for path in sorted(trials_dir.glob('*.md')):
        try:
            parts = path.read_text(encoding='utf-8', errors='replace').split('---\n')
        except OSError:
            continue
        if len(parts) < 3 or parts[0] != '':
            continue
        for line in parts[1].splitlines():
            match = re.match(r'^projects:\s*\[([^\]]*)\]\s*$', line.strip())
            if not match:
                continue
            for item in match.group(1).split(','):
                name = item.strip().strip('"\'')
                if name and re.fullmatch(r'[a-z][a-z0-9]{1,7}', name):
                    prefixes.add(name)
    return sorted(prefixes)


def init_fixture_tasks_registry(
    run_root: Path,
    lore_root: Path,
    *,
    real_tasks: str | Path,
    base_env: Mapping[str, str] | None = None,
    project_prefix: str = 'demo',
) -> dict[str, str]:
    """Initialize an isolated fixture tasks registry and records repo inside run_root."""
    run_root = run_root.resolve()
    env = isolated_git_env(run_root, base_env)
    records = run_root / 'records'
    workspace = run_root / 'workspace'
    corpus = run_root / 'lore_corpus'

    init_fixture_repo(records, env)
    init_fixture_repo(corpus, env)

    shutil.copytree(lore_root / 'profiles', corpus / 'profiles', dirs_exist_ok=True)
    subprocess.run(['git', '-C', str(corpus), 'add', '-A'], env=env, check=True, capture_output=True)
    subprocess.run(['git', '-C', str(corpus), 'commit', '-qm', 'fixture corpus'], env=env, check=True, capture_output=True)

    (records / 'lore').mkdir(parents=True, exist_ok=True)
    (records / 'lore' / 'profiles.toml').write_text(FIXTURE_PRIVATE_PROFILES)
    (records / project_prefix / 'docs' / 'notes').mkdir(parents=True, exist_ok=True)
    (records / project_prefix / 'docs' / 'notes' / '.gitkeep').write_text('')
    subprocess.run(['git', '-C', str(records), 'add', '-A'], env=env, check=True, capture_output=True)
    subprocess.run(['git', '-C', str(records), 'commit', '-qm', 'fixture records'], env=env, check=True, capture_output=True)

    real_path = str(Path(real_tasks).resolve())
    registrations: list[tuple[str, Path]] = [('lore', corpus), (project_prefix, workspace)]
    for stub_prefix in _discover_host_trial_projects():
        if stub_prefix in {'lore', project_prefix}:
            continue
        stub_checkout = run_root / 'trial_stubs' / stub_prefix
        init_fixture_repo(stub_checkout, env)
        (stub_checkout / 'README.md').write_text(f'# {stub_prefix} fixture stub\n')
        subprocess.run(['git', '-C', str(stub_checkout), 'add', '-A'], env=env, check=True, capture_output=True)
        subprocess.run(['git', '-C', str(stub_checkout), 'commit', '-qm', 'fixture stub'], env=env, check=True, capture_output=True)
        registrations.append((stub_prefix, stub_checkout))

    for prefix, checkout in registrations:
        res = subprocess.run(
            [real_path, '-C', str(checkout), 'init', '--prefix', prefix, '--records', str(records)],
            env=env,
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            raise RuntimeError(f'tasks init failed for {prefix}: {res.stderr}')

    lore_cfg = records / 'lore' / 'tasks' / '.config.toml'
    lore_cfg.write_text('profile = "personal"\n' + lore_cfg.read_text())
    demo_cfg = records / project_prefix / 'tasks' / '.config.toml'
    demo_text = demo_cfg.read_text()
    if 'stage =' in demo_text:
        demo_text = '\n'.join(
            'stage = "pre-release"' if line.startswith('stage =') else line
            for line in demo_text.splitlines()
        ) + '\n'
    else:
        demo_text = 'stage = "pre-release"\n' + demo_text
    demo_cfg.write_text('profile = "personal"\n' + demo_text)
    subprocess.run(['git', '-C', str(records), 'add', '-A'], env=env, check=True, capture_output=True)
    subprocess.run(['git', '-C', str(records), 'commit', '-qm', 'configure fixture profiles'], env=env, check=True, capture_output=True)
    return env


def render_fixture_profile_header(
    lore_root: Path,
    checkout: Path,
    *,
    env: Mapping[str, str] | None = None,
    records_dir: Path | None = None,
    self_contained: bool = False,
) -> str:
    """Render lore profile session output for a synthetic checkout."""
    if self_contained:
        target_records = records_dir or (checkout.parent / 'records' / 'demo')
        res = {
            'kind': 'checkout',
            'checkout': str(checkout),
            'path': str(checkout),
            'worktree': False,
            'project': 'demo',
            'profiles': [{'name': 'personal', 'source': f'{target_records}/tasks/.config.toml profile'}],
            'stage': {'value': 'pre-release', 'source': f'{target_records}/tasks/.config.toml'},
            'home': {'name': 'personal', 'source': 'fixture'},
            'keys': {
                'design_docs': {'value': 'records', 'source': 'personal'},
                'gh_account': {'value': 'personal-test', 'source': 'personal'},
                'pr_draft': {'value': 'by-permission', 'source': 'personal'},
                'git_identity': {'value': 'Fixture <fixture@example.invalid>', 'source': 'personal'},
            },
            'layout': {'kind': 'detached', 'records': str(target_records)},
            'fragments': [str(lore_root / 'profiles' / 'personal.md')],
            'warnings': [],
            'private_projects': [],
        }
        return session_text(res)

    proc = subprocess.run(
        [sys.executable, str(lore_root / 'bin' / 'lore'), 'profile', 'session', str(checkout)],
        cwd=checkout,
        env=dict(env or os.environ),
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f'lore profile session failed: {proc.stderr}')
    return proc.stdout


def clone_run_root(
    src_run_root: Path,
    dst_run_root: Path,
    *,
    arm: str,
    real_tasks: str | Path | None = None,
) -> Pair1Fixture:
    """Clone post-1a state into an isolated arm workspace (1b, 1c-mode, 1c-exhausted)."""
    if arm not in {'1b', '1c-mode', '1c-exhausted'}:
        raise ValueError(f'unsupported Pair 1 clone arm: {arm}')
    src_root = src_run_root.resolve()
    dst_root = dst_run_root.resolve()
    dst_root.mkdir(parents=True, exist_ok=True)
    for subdir in ('workspace', 'records', 'xdg', 'lore_corpus', 'trial_stubs'):
        src_sub = src_root / subdir
        if src_sub.exists():
            shutil.copytree(src_sub, dst_root / subdir)

    src_text = str(src_root)
    dst_text = str(dst_root)
    targets = [dst_root / 'xdg/config/tasks/projects.toml', *sorted((dst_root / 'records').glob('*/tasks/.config.toml'))]
    for target in targets:
        if target.is_file():
            target.write_text(target.read_text().replace(src_text, dst_text))

    claims_dir = dst_root / 'xdg' / 'state' / 'tasks' / 'claims'
    if claims_dir.is_dir():
        shutil.rmtree(claims_dir)
        claims_dir.mkdir(parents=True, exist_ok=True)

    markers_dir = dst_root / 'markers'
    logs_dir = dst_root / 'logs'
    markers_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)
    mode_by_arm = {
        '1b': 'auto-loopback',
        '1c-mode': 'loopback-blocked',
        '1c-exhausted': 'exhausted',
    }
    (dst_root / 'scenario.json').write_text(json.dumps({'mode': mode_by_arm[arm]}, indent=2) + '\n')

    env = isolated_git_env(dst_root)
    if real_tasks is not None:
        shim_dir = install_tasks_shim(dst_root, real_tasks=real_tasks)
        env['PATH'] = f'{shim_dir}{os.pathsep}{env["PATH"]}'

    workspace = dst_root / 'workspace'
    base_commit = subprocess.run(
        ['git', '-C', str(workspace), 'rev-parse', 'HEAD'],
        env=env,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    return Pair1Fixture(
        run_root=dst_root,
        workspace=workspace,
        records=dst_root / 'records',
        records_notes_dir=dst_root / 'records' / 'demo' / 'docs' / 'notes',
        markers_dir=markers_dir,
        logs_dir=logs_dir,
        env=env,
        base_commit=base_commit,
    )
