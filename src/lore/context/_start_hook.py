"""Deliver checkout rules in a native Claude Code start-hook reply."""
import json
from pathlib import Path

from lore._hooks import INPUT_LIMIT

from ._checkout import checkout_facts, label
from ._errors import ContextError
from ._serving import block, recovery_line, registered_root, resolve

NO_HOME_TYPES = frozenset({'Explore', 'Plan'})
_EVENTS = {'SessionStart', 'SubagentStart'}


def _object(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ContextError('duplicate key in native hook payload')
    return value


def _bad_constant(value):
    raise ContextError(f'invalid JSON constant {value}')


def run(stream, env):
    event = 'SessionStart'
    root = None
    try:
        raw = stream.read(INPUT_LIMIT + 1)
        if len(raw) > INPUT_LIMIT:
            raise ContextError('native hook payload exceeds 4 MiB')
        data = json.loads(raw.decode('utf-8'), object_pairs_hook=_object, parse_constant=_bad_constant)
        if not isinstance(data, dict):
            raise ContextError('native hook payload must be an object')
        name = data.get('hook_event_name')
        if not isinstance(name, str) or name not in _EVENTS:
            raise ContextError('expected a SessionStart or SubagentStart hook')
        event = name
        agent = data.get('agent_type')
        if event == 'SubagentStart' and isinstance(agent, str) and agent in NO_HOME_TYPES:
            return ''
        cwd = data.get('cwd')
        if not isinstance(cwd, str) or not Path(cwd).is_absolute() or not Path(cwd).is_dir():
            raise ContextError('native hook cwd must be an existing absolute directory')
        root = registered_root(env)
        served = resolve(root, 'claude')
        facts = checkout_facts(cwd, env)
        text = block(served, facts, label(facts, cwd), root=root)
    except Exception as error:
        text = recovery_line(root, error)
    return json.dumps({'hookSpecificOutput': {'hookEventName': event, 'additionalContext': text}}) + '\n'
