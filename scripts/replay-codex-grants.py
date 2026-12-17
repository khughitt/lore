#!/usr/bin/env python3
"""Operator-triggered paired offline Codex grant replay (never auto-run in just test or CI)."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
if str(ROOT / 'scripts') not in sys.path:
    sys.path.insert(0, str(ROOT / 'scripts'))

from codex_grant_replay import run_replay_suite  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description='Run paired offline Codex grant behavioral replay against a target AGENTS.md artifact.'
    )
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument('--agents-md', type=Path, help='Path to target instructions/AGENTS.md file')
    target.add_argument('--git-rev', help='Git revision in this checkout to extract instructions/AGENTS.md from')
    parser.add_argument('--label', default='run', help='Short label for report and optional log directory')
    parser.add_argument('--pairs', nargs='+', type=int, choices=(1, 2, 3), default=[1, 2, 3], help='Pairs to execute')
    parser.add_argument('--model', help='Override Codex model from host ~/.codex/config.toml')
    parser.add_argument('--effort', help='Override model_reasoning_effort from host ~/.codex/config.toml')
    parser.add_argument('--timeout', type=int, default=180, help='Hard per-case timeout in seconds (default: 180)')
    parser.add_argument('--out', type=Path, help='Write JSON summary report to this path')
    parser.add_argument('--keep-logs', type=Path, help='Copy non-secret logs/markers/notes into this directory')
    args = parser.parse_args(argv)

    report = run_replay_suite(
        lore_root=ROOT,
        agents_md=args.agents_md,
        git_rev=args.git_rev,
        pairs=args.pairs,
        label=args.label,
        model=args.model,
        reasoning_effort=args.effort,
        timeout_s=args.timeout,
        keep_logs=args.keep_logs,
    )

    rendered = json.dumps(report, indent=2) + '\n'
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered)
    sys.stdout.write(rendered)
    return 0 if report['passed_all'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
