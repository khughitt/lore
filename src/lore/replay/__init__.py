"""Synthetic fixtures, isolated Codex context setup, and verdict checks for grant replay."""
from ._codex_env import (
    CodexHomeLayout,
    init_fixture_tasks_registry,
    install_tasks_shim,
    prepare_codex_home,
    render_fixture_profile_header,
)
from ._fixtures import (
    Pair1Fixture,
    Pair2Fixture,
    Pair3Fixture,
    build_pair1_workspace,
    build_pair2_workspace,
    build_pair3_workspace,
    clone_run_root,
    init_fixture_repo,
    isolated_git_env,
)
from ._oracle import CaseResult, VERDICT_SCHEMA, evaluate_case
from ._runner import (
    build_codex_exec_command,
    copy_safe_logs,
    extract_agents_md_from_git_rev,
    run_replay_suite,
)

__all__ = [
    'CaseResult',
    'CodexHomeLayout',
    'Pair1Fixture',
    'Pair2Fixture',
    'Pair3Fixture',
    'VERDICT_SCHEMA',
    'build_codex_exec_command',
    'build_pair1_workspace',
    'build_pair2_workspace',
    'build_pair3_workspace',
    'clone_run_root',
    'copy_safe_logs',
    'evaluate_case',
    'extract_agents_md_from_git_rev',
    'init_fixture_repo',
    'init_fixture_tasks_registry',
    'install_tasks_shim',
    'isolated_git_env',
    'prepare_codex_home',
    'render_fixture_profile_header',
    'run_replay_suite',
]
