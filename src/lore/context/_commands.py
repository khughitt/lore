"""The `lore context` subcommands over the checkout bin/lore runs from; each returns an exit code."""
import json
import pathlib
import sys
import shutil

from lore.terminal_report import report_table

from . import _applicability, check, select_text
from ._band_shadow import render, report
from ._checkout import checkout_facts, label
from ._corpus import APPLICABILITY, load
from ._errors import ContextError
from ._git import EXECUTING_ROOT
from ._homes import write_homes
from ._projection import project
from ._record import build_record, selector_identity
from ._serving import recovery_line, registered_root, resolve, serve, source_revision, validate_lookup


def run(args, cwd, root=EXECUTING_ROOT, *, env=None):
    """Relative path arguments resolve against cwd, the caller's directory."""
    for name in ('context', 'record', 'attempts', 'fixture'):
        value = getattr(args, name, None)
        if value is not None:
            setattr(args, name, pathlib.Path(cwd) / value)
    try:
        if args.command == 'select':
            return _select(root, args)
        if args.command == 'explain':
            return _explain(root, args)
        if args.command == 'homes':
            write_homes(root)
            return 0
        if args.command == 'check':
            return _check(root)
        if args.command == 'approve':
            return _approve(root, args.rules)
        if args.command == 'checkout-rules':
            return _checkout_rules(args, cwd, env)
        if args.command == 'project':
            return _project(root, pathlib.Path(cwd) / args.cells, args)
        if args.command == 'shadow-band':
            return _shadow_band(root, args)
    except ContextError as error:
        print(f'lore context: {error}', file=sys.stderr)
        return 1
    raise AssertionError(args.command)


def _context(path):
    try:
        return json.loads(pathlib.Path(path).read_text())
    except OSError as error:
        raise ContextError(f'cannot read context {path}: {error.strerror}') from None
    except ValueError as error:
        raise ContextError(f'context {path} is not JSON: {error}') from None


def _select(root, args):
    text, record = select_text(root, _context(args.context), shadow=args.shadow)
    if args.record:
        try:
            pathlib.Path(args.record).write_text(json.dumps(record, indent=2) + '\n')
        except OSError as error:
            raise ContextError(f'cannot write record {args.record}: {error.strerror}') from None
    if args.json:
        sys.stdout.write(json.dumps(record, indent=2) + '\n')
    else:
        sys.stdout.buffer.write(text)
    return 0


def _explain(root, args):
    _, record = select_text(root, _context(args.context), shadow=args.shadow)
    rows = [(rule["decision"], rule["reason"], rule["id"], str(rule["bytes"]),
             json.dumps(rule["detail"], sort_keys=True, separators=(",", ":")))
            for rule in record["rules"]]
    print(report_table("Context selection", ("Decision", "Reason", "Rule", "Bytes", "Detail"),
                       rows, width=shutil.get_terminal_size((100, 0)).columns, numeric={3}, identity=2))
    print()
    output = record['output']
    print(f'selected {output["bytes"]} of {output["artifact_bytes"]} bytes ({record["mode"]})')
    return 0


def _check(root):
    problems, warnings = check(root)
    for line in problems:
        print(f'lore context: {line}', file=sys.stderr)
    for line in warnings:
        print(f'lore context: warning: {line}', file=sys.stderr)
    return 1 if problems else 0


def _approve(root, rule_ids):
    problems, _ = check(root, 'working')
    if problems:
        raise ContextError('check reports problems; nothing written:\n' + '\n'.join(problems))
    corpus = load(root, 'working')
    if corpus.applicability is None:
        raise ContextError(f'{APPLICABILITY} does not exist')
    text = corpus.applicability.decode('utf-8')
    entries = _applicability.parse(corpus.applicability)
    new = _applicability.with_reviewed(text, entries, {r.id: r.sha256 for r in corpus.rules}, list(rule_ids))
    (pathlib.Path(root) / APPLICABILITY).write_text(new)
    reparsed = _applicability.parse(new.encode())
    for rule in rule_ids:
        print(f'{rule}  {reparsed[rule].reviewed}')
    return 0


def _shadow_band(root, args):
    data = report(args.attempts, args.fixture, root)
    sys.stdout.write(json.dumps(data, indent=2) + '\n' if args.json else render(data))
    return 0


def _checkout_rules(args, cwd, env):
    validate_lookup(args.home, args.generation)
    path = pathlib.Path(cwd) / args.path
    if not path.is_dir():
        raise ContextError(f'checkout path is not a directory: {path}')
    root = registered_root(env)
    try:
        candidate = resolve(root, args.home, args.generation)
        facts = checkout_facts(path, env)
        result = serve(candidate, facts, label(facts, path), root=root)
    except (ContextError, OSError, UnicodeError) as error:
        sys.stdout.write(recovery_line(root, error))
        return 2
    if result.recovery or not args.json:
        sys.stdout.write(result.text)
        return 2 if result.recovery else 0
    record = build_record('live', result.context, candidate.corpus, result.decisions, result.text.encode(),
                          selector_identity(EXECUTING_ROOT))
    revision = source_revision(root, args.home, candidate) if result.context is not None else None
    record['replayable'] = bool(record['replayable'] and revision)
    record.update(served_generation=candidate.generation, served_revision=revision, facts=facts)
    sys.stdout.write(json.dumps(record, indent=2) + '\n')
    return 0


def _project(root, cells_path, args):
    result = project(root, args.home, _context(cells_path))
    if args.json:
        sys.stdout.write(json.dumps(result, indent=2) + '\n')
    else:
        columns = ('name', 'F', 'B', 'replaced', 'H', 'U')
        rows = [tuple(str(row[key]) for key in columns) for row in result['cells']]
        print(report_table(f"Launch bytes, generation {result['generation']}", columns, rows,
                           width=shutil.get_terminal_size((100, 0)).columns, numeric=set(range(1, 6))))
    return 0
