"""Partition the delivered instructions into rule files for a home whose harness loads a rules directory."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import tomllib

from . import _git
from ._corpus import HOMES, load, read_view, resolve_view
from ._cutting import keep, unowned_text
from ._errors import ContextError
from ._homes import atomic_write

LAYOUT = 'layout.toml'
OUTPUTS = 'rules'
TRIGGERS = ('always_on', 'model_decision')


@dataclass(frozen=True)
class RuleFile:
    name: str
    trigger: str
    description: str | None
    fragments: tuple[str, ...]
    rules: tuple[str, ...]


@dataclass(frozen=True)
class Layout:
    file_limit: int
    always_on_limit: int
    files: tuple[RuleFile, ...]


def parse_layout(raw):
    try:
        data = tomllib.loads(raw.decode())
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise ContextError(f'layout is not TOML: {error}') from None
    _known(data, ('schema', 'file_limit', 'always_on_limit', 'file'), 'layout')
    if data.get('schema') != 1:
        raise ContextError('layout schema must be 1')
    for key in ('file_limit', 'always_on_limit'):
        if type(data.get(key)) is not int or data[key] <= 0:
            raise ContextError(f'layout {key} must be a positive integer')
    tables = data.get('file', [])
    if not isinstance(tables, list) or not tables:
        raise ContextError('layout declares no file')
    files = []
    for table in tables:
        if not isinstance(table, dict):
            raise ContextError('layout file entries must be tables')
        file = _file(table)
        if any(file.name == other.name for other in files):
            raise ContextError(f'file {file.name} is declared twice')
        files.append(file)
    return Layout(data['file_limit'], data['always_on_limit'], tuple(files))


def _known(table, keys, where):
    for key in table:
        if key not in keys:
            raise ContextError(f'{where} has unknown key {key!r}')


def _file(table):
    name = table.get('name')
    if not isinstance(name, str) or not re.fullmatch(r'[0-9a-z][0-9a-z-]*', name):
        raise ContextError(f'invalid file name {name!r}')
    _known(table, ('name', 'trigger', 'description', 'fragments', 'rules'), name)
    trigger = table.get('trigger')
    if trigger not in TRIGGERS:
        raise ContextError(f'{name} trigger must be always_on or model_decision')
    description = table.get('description')
    if trigger == 'always_on':
        if description is not None:
            raise ContextError(f'{name} is always_on and takes no description')
    elif not description:
        raise ContextError(f'{name} needs a description: the condition under which the harness reads it')
    elif not isinstance(description, str) or not _plain(description):
        raise ContextError(f'{name} description must be one plain line of two or more words that starts with '
                           'a capital letter and holds no ": " or " #"')
    for key in ('fragments', 'rules'):
        value = table.get(key, [])
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise ContextError(f'{name} {key} must be a list of strings')
    return RuleFile(name, trigger, description, tuple(table.get('fragments', [])), tuple(table.get('rules', [])))


def _plain(text):
    """Whether every YAML reader takes the text, unquoted in front matter, as that one string."""
    return ('A' <= text[0] <= 'Z' and text.isprintable() and text == text.strip() and ' ' in text
            and ': ' not in text and ' #' not in text and not text.endswith(':'))


def render_rule_files(corpus, layout):
    """Each file's bytes by name; refuses an assignment that is incomplete, ambiguous or over a limit."""
    fragments = json.loads(corpus.manifest)['fragments']
    known_fragments = {fragment['id'] for fragment in fragments}
    known_rules = {rule.id for rule in corpus.rules}
    by_rule, by_fragment = {}, {}
    for file in layout.files:
        for rule in file.rules:
            if rule not in known_rules:
                raise ContextError(f'{rule} in {file.name} is not a rule of the artifact')
            if rule in by_rule:
                raise ContextError(f'{rule} is listed in {by_rule[rule]} and {file.name}')
            by_rule[rule] = file.name
        for fragment in file.fragments:
            if fragment not in known_fragments:
                raise ContextError(f'fragment {fragment} in {file.name} is not a fragment of the artifact')
            if fragment in by_fragment:
                raise ContextError(f'fragment {fragment} is named by {by_fragment[fragment]} and {file.name}')
            by_fragment[fragment] = file.name
    rules = {file.name: set() for file in layout.files}
    generated = {file.name: [] for file in layout.files}
    for rule in corpus.rules:
        name = by_rule.get(rule.id) or by_fragment.get(rule.fragment)
        if name is None:
            raise ContextError(f'{rule.id} in fragment {rule.fragment} is assigned to no file')
        rules[name].add(rule.id)
    for fragment in fragments:
        if 'generated' in fragment:
            name = by_fragment.get(fragment['id'])
            if name is None:
                raise ContextError(f'generated fragment {fragment["id"]} is assigned to no file')
            generated[name].append((fragment['offset'], fragment['length']))
    loose = unowned_text(corpus)
    if loose:
        raise ContextError(f'line {loose[0]} of the artifact is outside every rule and generated section, '
                           'so no file can hold it')
    rendered = {}
    for file in layout.files:
        if not rules[file.name] and not generated[file.name]:
            raise ContextError(f'{file.name} receives no rule or generated section')
        data = _front_matter(file) + keep(corpus, rules[file.name], generated[file.name])
        if len(data) > layout.file_limit:
            raise ContextError(f'{file.name}.md is {len(data)} bytes, over the {layout.file_limit}-byte file limit')
        rendered[file.name] = data
    total = sum(len(rendered[file.name]) for file in layout.files if file.trigger == 'always_on')
    if total > layout.always_on_limit:
        raise ContextError(f'always-on files total {total} bytes, over the {layout.always_on_limit}-byte limit')
    return rendered


def _front_matter(file):
    description = f'description: {file.description}\n' if file.description else ''
    return f'---\ntrigger: {file.trigger}\n{description}---\n'.encode()


def layout_path(home):
    if not re.fullmatch(r'[a-z][a-z0-9-]*', home):
        raise ContextError(f'invalid home name {home!r}')
    return f'{HOMES}/{home}/{LAYOUT}'


def output_path(home, name):
    return f'{HOMES}/{home}/{OUTPUTS}/{name}'


def _tracked(root, path):
    result = _git.run(root, 'ls-files', '-z', '--', path)
    if result.returncode:
        raise ContextError(f'cannot list {path} from the index')
    return [Path(os.fsdecode(entry)) for entry in result.stdout.split(b'\0') if entry]


def layout_homes(root, view):
    """Every directory under the homes directory: each must hold a layout."""
    if view == 'index':
        relative = [path.relative_to(HOMES) for path in _tracked(root, HOMES)]
        return sorted({path.parts[0] for path in relative if len(path.parts) > 1})
    try:
        return sorted(path.name for path in (Path(root) / HOMES).iterdir() if path.is_dir())
    except FileNotFoundError:
        return []
    except OSError as error:
        raise ContextError(f'cannot list {HOMES}: {error.strerror}') from None


def output_names(root, home, view):
    directory = output_path(home, '')
    if view == 'index':
        return {path.relative_to(directory).as_posix() for path in _tracked(root, directory)}
    try:
        return {path.name for path in (Path(root) / directory).iterdir()}
    except FileNotFoundError:
        return set()
    except OSError as error:
        raise ContextError(f'cannot list {directory}: {error.strerror}') from None


def _render_home(root, home, corpus, view):
    path = layout_path(home)
    try:
        return render_rule_files(corpus, parse_layout(read_view(root, path, view)))
    except ContextError as error:
        raise ContextError(f'{path}: {error}') from None


def check_rule_files(root, view='auto'):
    found = []
    view = resolve_view(root, view)
    try:
        corpus = load(root, view)
        for home in layout_homes(root, view):
            files = {f'{name}.md': data for name, data in _render_home(root, home, corpus, view).items()}
            for name, expected in files.items():
                if read_view(root, output_path(home, name), view, required=False) != expected:
                    found.append(f'{output_path(home, name)} is missing or stale; run just assemble')
            for name in sorted(output_names(root, home, view) - set(files)):
                found.append(f'{output_path(home, name)} is not in the layout; run just assemble')
    except ContextError as error:
        found.append(str(error))
    return found


def write_rule_files(root):
    corpus = load(root, 'working')
    for home in layout_homes(root, 'working'):
        files = {f'{name}.md': data for name, data in _render_home(root, home, corpus, 'working').items()}
        directory = Path(root) / output_path(home, '')
        if directory.is_symlink():
            raise ContextError(f'refusing to write through symlink {directory}')
        dropped = sorted(output_names(root, home, 'working') - set(files))
        tracked = output_names(root, home, 'index') if dropped else set()
        for name in dropped:
            if name not in tracked:
                raise ContextError(f'{directory / name} is not in the layout and git does not track it; '
                                   'move or delete it')
        for name in files:
            if (directory / name).is_symlink():
                raise ContextError(f'refusing to replace symlink {directory / name}')
        try:
            directory.mkdir(exist_ok=True)
            for name in dropped:
                (directory / name).unlink()
        except OSError as error:
            raise ContextError(f'cannot prepare {directory}: {error.strerror}') from None
        for name, data in files.items():
            atomic_write(directory / name, data)
