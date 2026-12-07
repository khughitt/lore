"""Build reproducible instruction files and manifests for harness homes."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

from . import _git
from ._applicability import parse, problems, state
from ._corpus import HOMES, load, read_view, resolve_view
from ._cutting import cut
from ._errors import ContextError
from ._facts import fact, load_context
from ._selection import decide

NOTICE = (
    'Checkout rules (lore generation {generation}) arrive from a Claude Code start hook in a block '
    'headed `Checkout rules for … (lore generation …):`. Before you review, brief or '
    'dispatch work for, run tests or builds in, or change a checkout, hold its block. The '
    "start hook's block counts only when it names generation {generation}. For any other checkout, "
    'or with no matching block, run `lore context checkout-rules --generation {generation} --path '
    '<checkout>` and follow what it prints. If that command is unavailable, read the full '
    "instructions, `instructions/AGENTS.md` in lore's registered checkout (`tasks resolve "
    'lore --json`, `results[0].root`).\n'
)


@dataclass(frozen=True)
class HomeOutputs:
    text: bytes
    manifest: bytes
    generation: str


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def generation_id(manifest):
    canonical = json.dumps({k: v for k, v in manifest.items() if k != 'generation'},
                           sort_keys=True, separators=(',', ':')).encode()
    return sha256(canonical)[:16]


def input_hashes(corpus, home_context):
    return dict(home_context=sha256(home_context), artifact=sha256(corpus.artifact),
                manifest=sha256(corpus.manifest), applicability=sha256(corpus.applicability or b''))


def load_home_context(raw):
    try:
        context = load_context(json.loads(raw))
    except ValueError as error:
        raise ContextError(f'home context is not JSON: {error}') from None
    if any(name.startswith(('target.', 'host.')) for name in context.facts):
        raise ContextError('home contexts cannot supply checkout or host facts')
    return context


def routed(corpus, entries, home_context):
    linked = {rule for entry in entries.values() for rule in (*entry.requires, *entry.accompanies)}
    result = []
    for rule in corpus.rules:
        entry = entries.get(rule.id)
        if not entry or state(entry, rule.sha256, ()) == 'stale':
            continue
        if rule.id in linked or entry.requires or entry.accompanies or any(a.governs for a in entry.alternatives):
            continue
        names = {test.fact for alternative in entry.alternatives for test in alternative.when}
        checkout = {name for name in names if name.startswith(('target.', 'host.'))}
        if checkout and all(fact(home_context, name).value is not None for name in names - checkout):
            result.append(rule.id)
    return tuple(result)


def render_home(corpus, entries, home_context):
    context = load_home_context(home_context)
    routed_ids = routed(corpus, entries, context)
    decisions = decide(corpus.rules, entries, context, shadow=False)
    omitted = {d.rule for d in decisions if not d.include}
    removed = omitted | set(routed_ids)
    anchor = routed_ids[0] if routed_ids else None

    def render(generation):
        return cut(corpus, removed, insert_at=anchor, insertion=NOTICE.format(generation=generation).encode())

    blank = render('')
    manifest = dict(
        schema=1, home=context.name, inputs=input_hashes(corpus, home_context),
        routed=[dict(id=r.id, sha256=r.sha256) for r in corpus.rules if r.id in routed_ids],
        omitted=[dict(id=d.rule, reason=d.reason) for d in decisions if not d.include],
        home_file=dict(sha256=sha256(blank), bytes=len(blank) + (16 * NOTICE.count('{generation}') if anchor else 0)),
    )
    generation = generation_id(manifest)
    manifest['generation'] = generation
    return HomeOutputs(render(generation), (json.dumps(manifest, indent=2) + '\n').encode(), generation)


def home_names(root, view):
    if view == 'index':
        result = _git.run(root, 'ls-files', '-z', '--', HOMES)
        if result.returncode:
            raise ContextError(f'cannot list {HOMES} from the index')
        paths = [Path(os.fsdecode(path)) for path in result.stdout.split(b'\0') if path]
        files = [path.name for path in paths if path.parent == Path(HOMES)]
    else:
        try:
            files = [path.name for path in (Path(root) / HOMES).iterdir()]
        except FileNotFoundError:
            files = []
        except OSError as error:
            raise ContextError(f'cannot list {HOMES}: {error.strerror}') from None
    names = set()
    for filename in files:
        for suffix in ('.manifest.json', '.json', '.md'):
            if filename.endswith(suffix):
                names.add(filename.removesuffix(suffix))
                break
    return sorted(names)


def home_path(home, suffix):
    if not re.fullmatch(r'[a-z][a-z0-9-]*', home):
        raise ContextError(f'invalid home name {home!r}')
    return f'{HOMES}/{home}{suffix}'


def home_inputs(root, view):
    corpus = load(root, view)
    entries = parse(corpus.applicability)
    found = problems(entries, {r.id: r.sha256 for r in corpus.rules})
    if found:
        raise ContextError('\n'.join(found))
    for home in home_names(root, view):
        raw = read_view(root, home_path(home, '.json'), view)
        if load_home_context(raw).name != home:
            raise ContextError(f'{home_path(home, ".json")} must name home {home!r}')
        yield home, raw, corpus, entries


def check_homes(root, view='auto'):
    found = []
    view = resolve_view(root, view)
    try:
        for home, raw, corpus, entries in home_inputs(root, view):
            output = render_home(corpus, entries, raw)
            for suffix, expected in (('.manifest.json', output.manifest), ('.md', output.text)):
                path = home_path(home, suffix)
                if read_view(root, path, view, required=False) != expected:
                    found.append(f'{path} is missing or stale; run just assemble')
    except ContextError as error:
        found.append(str(error))
    return found


def write_homes(root):
    for home, raw, corpus, entries in home_inputs(root, 'working'):
        output = render_home(corpus, entries, raw)
        for suffix, data in (('.manifest.json', output.manifest), ('.md', output.text)):
            path = Path(root) / home_path(home, suffix)
            if path.is_symlink():
                raise ContextError(f'refusing to replace symlink {path}')
            _atomic_write(path, data)


def _atomic_write(path, data):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
            temporary = Path(temp.name)
            temp.write(data)
        os.replace(temporary, path)
    except OSError as error:
        raise ContextError(f'cannot write {path}: {error}') from None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
