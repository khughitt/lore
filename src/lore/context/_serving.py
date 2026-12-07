"""Validate one home generation and render the checkout rules it routes."""
from dataclasses import dataclass
import json
from pathlib import Path
import re

from lore._configuration import ProfileError
from lore._tasks import query

from . import _git
from ._applicability import parse
from ._corpus import APPLICABILITY, ARTIFACT, MANIFEST, Corpus, from_bytes, read_view
from ._errors import ContextError
from ._facts import load_context
from ._homes import generation_id, home_inputs, home_path, input_hashes, render_home, sha256
from ._selection import Decision, decide

LIMIT = 9000
DETAIL_LIMIT = 200
_MAX_LABEL = 32
_POINTER = ("Before you review, brief, dispatch, test, build or change in another checkout, "
            "run the checkout-rules lookup named in your instructions' Checkout rules line.")


@dataclass(frozen=True)
class Served:
    generation: str
    manifest: dict
    corpus: Corpus
    home_context: bytes
    revision: str | None = None

    @property
    def entries(self):
        return parse(self.corpus.applicability)


@dataclass(frozen=True)
class Verified:
    pass


@dataclass(frozen=True)
class Degraded:
    reason: str


@dataclass(frozen=True)
class Unusable:
    reason: str


@dataclass(frozen=True)
class Delivery:
    text: str
    decisions: tuple[Decision, ...] = ()
    context: dict | None = None
    recovery: bool = False


def units(text):
    return len(text.encode('utf-16-le', errors='replace')) // 2


def _bounded(text, limit):
    line = ' '.join(str(text).splitlines())
    return line.encode('utf-16-le', errors='replace')[:limit * 2].decode('utf-16-le', errors='ignore')


def _ranges(served):
    wanted = {item['id'] for item in served.manifest['routed']}
    return tuple(r for r in served.corpus.rules if r.id in wanted)


def _slice(corpus, rule):
    return corpus.artifact[rule.offset:rule.offset + rule.length]


def verify(served):
    manifest = served.manifest
    if (not isinstance(manifest, dict) or type(manifest.get('schema')) is not int or manifest['schema'] != 1
            or not re.fullmatch(r'[0-9a-f]{16}', served.generation)
            or manifest.get('generation') != served.generation
            or generation_id(manifest) != served.generation):
        return Unusable('invalid home manifest or generation id')
    expected = manifest.get('inputs')
    actual = input_hashes(served.corpus, served.home_context)
    if not isinstance(expected, dict) or expected.keys() != actual.keys():
        return Unusable('invalid home manifest input hashes')
    for name in ('artifact', 'manifest'):
        if expected[name] != actual[name]:
            return Unusable(f'{name} does not match the home generation')

    routes = manifest.get('routed')
    if not isinstance(routes, list) or any(
        not isinstance(item, dict) or not isinstance(item.get('id'), str) for item in routes
    ):
        return Unusable('invalid home manifest routed set')
    pinned = [{'id': rule.id, 'sha256': rule.sha256} for rule in _ranges(served)]
    if pinned != routes or any(sha256(_slice(served.corpus, r)) != r.sha256 for r in _ranges(served)):
        return Unusable('routed rules do not match the home generation')

    drift = [name for name in ('applicability', 'home_context') if expected[name] != actual[name]]
    return Degraded(f'{", ".join(drift)} does not match the home generation') if drift else Verified()


def recovery_line(root_text, detail):
    where = '`instructions/AGENTS.md` in the registered lore checkout (`tasks resolve lore --json`, `results[0].root`)'
    if root_text is not None:
        path = str(Path(root_text) / ARTIFACT)
        if units(str(root_text)) <= 4096 and len(path.splitlines()) == 1 and '`' not in path:
            where = f'`{path}`'
    return f'Checkout rules unavailable — {_bounded(detail, DETAIL_LIMIT)}. Read the full instructions at {where}.\n'


def _render(served, label, rules, detail=None):
    heading = f'Checkout rules for {_bounded(label, _MAX_LABEL)} (lore generation {served.generation}):\n'
    failure = '' if detail is None else f'Checkout rules degraded — {_bounded(detail, DETAIL_LIMIT)}\n'
    body = b''.join(_slice(served.corpus, rule) for rule in rules).decode()
    return heading + failure + body + _POINTER + '\n'


def serve(served, facts, label, *, root=None):
    """Return the block and the decisions over the manifest's routed set."""
    outcome = verify(served)
    if isinstance(outcome, Unusable):
        return Delivery(recovery_line(root, outcome.reason), recovery=True)
    rules = _ranges(served)
    context_data = None
    if isinstance(outcome, Verified):
        try:
            if any(not name.startswith(('target.', 'host.')) for name in facts):
                raise ContextError('checkout facts may only name target or host facts')
            home = json.loads(served.home_context)
            context_data = {**home, 'facts': {**home.get('facts', {}), **facts}}
            context = load_context(context_data)
            decisions = decide(rules, served.entries, context, shadow=False)
        except (ContextError, ValueError) as error:
            outcome = Degraded(str(error))
    if isinstance(outcome, Degraded):
        detail = outcome.reason
        decisions = tuple(Decision(r.id, True, 'generation-degraded', {'reason': _bounded(detail, DETAIL_LIMIT)},
                                   r.length) for r in rules)
        context_data = None
    else:
        detail = None
    kept = (r for r, d in zip(rules, decisions, strict=True) if d.include)
    text = _render(served, label, kept, detail)
    if units(text) > LIMIT:
        return Delivery(recovery_line(root, f'checkout block exceeds {LIMIT} UTF-16 code units'), recovery=True)
    return Delivery(text, decisions, context_data)


def block(served, facts, label, *, root=None):
    return serve(served, facts, label, root=root).text


def worst_cases(served):
    rules = _ranges(served)
    label, detail = 'x' * _MAX_LABEL, 'x' * DETAIL_LIMIT
    return {
        'success': units(_render(served, label, rules)),
        'failure': units(_render(served, label, rules, detail)),
        'recovery': units(recovery_line('/' + 'x' * 4095, detail)),
    }


def check_home_sizes(root, view):
    found = []
    for home, raw, corpus, entries in home_inputs(root, view):
        output = render_home(corpus, entries, raw)
        served = Served(output.generation, json.loads(output.manifest), corpus, raw)
        for case, size in worst_cases(served).items():
            if size > LIMIT:
                found.append(f'{home} checkout {case} block is {size} UTF-16 code units, exceeding {LIMIT}')
    return found


class GenerationMissing(ContextError):
    """A generation could not be located in the registered checkout's history."""


def registered_root(env):
    try:
        row = query(['resolve', 'lore', '--json'], env, timeout=2)['results'][0]
    except ProfileError as error:
        raise ContextError(f'cannot resolve the registered lore root: {error}') from None
    if row['status'] != 'resolved' or row['prefix'] != 'lore' or not Path(row['root']).is_dir():
        raise ContextError('registered lore root is unavailable')
    return Path(row['root'])


def validate_lookup(home, generation):
    home_path(home, '.manifest.json')
    if generation is not None and not re.fullmatch(r'[0-9a-f]{16}', generation):
        raise ContextError(f'invalid generation {generation!r}; expected 16 lowercase hexadecimal digits')


def _manifest(raw, home):
    try:
        value = json.loads(raw)
    except (UnicodeError, ValueError) as error:
        raise ContextError(f'home manifest is not JSON: {error}') from None
    generation = value.get('generation') if isinstance(value, dict) else None
    if not isinstance(generation, str) or value.get('home') != home:
        raise ContextError(f'invalid home manifest for {home}')
    return value


def _load_generation(home, manifest, read, revision=None):
    corpus = from_bytes(read(ARTIFACT), read(MANIFEST), read(APPLICABILITY, required=False))
    raw = read(home_path(home, '.json'), required=False) or b''
    return Served(manifest['generation'], manifest, corpus, raw, revision)


def _git_read(root, revision, path, *, required=True):
    result = _git.run(root, 'show', f'{revision}:{path}')
    if result.returncode == 0:
        return result.stdout
    if not required and b'does not exist in' in result.stderr:
        return None
    raise ContextError(f'cannot read {path} at {revision[:12]}')


def resolve(root, home, generation=None):
    """Use a working generation or the newest historical manifest that records the requested id."""
    validate_lookup(home, generation)
    manifest_path = home_path(home, '.manifest.json')

    def working(path, *, required=True):
        return read_view(root, path, 'working', required=required)

    try:
        current = _manifest(working(manifest_path), home)
    except ContextError:
        if generation is None:
            raise
    else:
        if generation is None or current['generation'] == generation:
            return _load_generation(home, current, working)

    try:
        log = _git.run(root, 'log', '--format=%H', '--', manifest_path)
        if log.returncode:
            raise ContextError('git log could not read home manifest history')
        for revision in log.stdout.decode('ascii').splitlines():
            raw = _git_read(root, revision, manifest_path, required=False)
            if raw is None:  # The path history includes deletion commits.
                continue
            manifest = _manifest(raw, home)
            if manifest['generation'] == generation:
                def historical(path, *, required=True):
                    return _git_read(root, revision, path, required=required)

                return _load_generation(home, manifest, historical, revision)
    except (ContextError, OSError, UnicodeError) as error:
        raise GenerationMissing(f'cannot read generation {generation}: {error}') from None
    raise GenerationMissing(f'unknown generation {generation} for {home}')


def source_revision(root, home, served):
    """Name a commit only when it can replay the served generation's inputs."""
    if served.revision is not None:
        return served.revision
    try:
        head = _git.run(root, 'rev-parse', '--verify', 'HEAD')
        if head.returncode:
            return None
        revision = head.stdout.decode('ascii').strip()

        def read(path, *, required=True):
            return _git_read(root, revision, path, required=required)

        manifest = _manifest(read(home_path(home, '.manifest.json')), home)
        if manifest != served.manifest:
            return None
        committed = _load_generation(home, manifest, read, revision)
    except (ContextError, OSError, UnicodeError):
        return None
    return revision if isinstance(verify(committed), Verified) else None
