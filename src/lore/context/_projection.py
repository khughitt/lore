"""Project per-cell launch bytes from a checked home and measured prior hook means."""
import math

from ._checkout import label
from ._corpus import read_view
from ._errors import ContextError
from ._facts import load_context
from ._homes import check_homes, home_path
from ._serving import resolve, serve


def project(root, home, cells):
    path = home_path(home, '.md')
    if not isinstance(cells, list) or not cells:
        raise ContextError('projection cells must be a nonempty JSON array')
    problems = check_homes(root, 'working')
    if problems:
        raise ContextError('\n'.join(problems))
    candidate = resolve(root, home)
    file_bytes = len(read_view(root, path, 'working'))
    rows = []
    for index, cell in enumerate(cells, 1):
        if not isinstance(cell, dict) or set(cell) != {'name', 'facts', 'preexisting_hook_mean'}:
            raise ContextError(f'cell {index}: expected name, facts and preexisting_hook_mean')
        name, facts, mean = cell['name'], cell['facts'], cell['preexisting_hook_mean']
        if not isinstance(name, str) or not name.strip() or not isinstance(facts, dict):
            raise ContextError(f'cell {index}: expected a nonempty name and a facts object')
        if type(mean) not in (int, float) or mean < 0 or (type(mean) is float and not math.isfinite(mean)):
            raise ContextError(f'cell {index}: preexisting_hook_mean must be a finite, nonnegative byte count')
        try:
            load_context({'schema': 1, 'name': name, 'facts': facts})
        except ContextError as error:
            raise ContextError(f'cell {index} ({name}): {error}') from None
        delivery = serve(candidate, facts, label(facts, None), root=root)
        if delivery.recovery or delivery.context is None:
            raise ContextError(f'cell {index} ({name}): {delivery.text.splitlines()[0]}')
        block_bytes = len(delivery.text.encode())
        replaced = 0  # The new block is additive. No existing hook part is replaced.
        hook_bytes = mean + block_bytes - replaced
        rows.append(dict(name=name, F=file_bytes, B=block_bytes, replaced=replaced,
                         H=hook_bytes, U=file_bytes + hook_bytes))
    return dict(generation=candidate.generation, inputs=candidate.manifest['inputs'], cells=rows)
