"""Validate one home generation and render the checkout rules it routes."""
from dataclasses import dataclass
import json
from pathlib import Path
import re

from ._applicability import parse
from ._corpus import ARTIFACT, Corpus
from ._errors import ContextError
from ._facts import load_context
from ._homes import generation_id, home_inputs, input_hashes, render_home, sha256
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
    where = (
        f'`{_bounded(Path(root_text) / ARTIFACT, 4096 + len(ARTIFACT) + 1)}`' if root_text is not None
        else '`instructions/AGENTS.md` in the registered lore checkout (`tasks resolve lore --json`, `results[0].root`)'
    )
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
