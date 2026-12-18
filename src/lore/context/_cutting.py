"""Remove rules' lines from the artifact, with the headings and blank runs they empty."""
import re

FENCE_OPEN = re.compile(rb' {0,3}(`{3,}|~{3,})(.*)\n$')
HEADING = re.compile(rb' {0,3}(#{1,6})(?:[ \t]|\n)')


def cut(corpus, omitted, *, insert_at=None, insertion=b''):
    """The artifact without the omitted rules (spec section 7); unchanged when nothing is omitted."""
    if not omitted:
        return corpus.artifact
    lines, kinds, owners = _classify(corpus)
    removed = [kind == 'rule' and owners[i] in omitted for i, kind in enumerate(kinds)]
    lost = list(removed)        # lines removed as rule text, before any section removal
    _empty_sections(lines, kinds, removed, lost)
    if insert_at is not None:
        index = owners.index(insert_at)
        lines.insert(index, insertion)
        kinds.insert(index, 'text')
        removed.insert(index, False)
    return _join(lines, kinds, removed)


def keep(corpus, rules, generated=()):
    """The artifact reduced to the given rules and generated ranges, under their headings."""
    lines, kinds, owners = _classify(corpus)
    removed, ends, offset = [], {}, 0
    for i, (line, kind, owner) in enumerate(zip(lines, kinds, owners)):
        if kind == 'rule':
            removed.append(owner not in rules)
        else:
            removed.append(kind == 'generated' and not any(s <= offset < s + n for s, n in generated))
        if kind == 'generated':
            if not i or kinds[i - 1] != 'generated':
                ends[i] = 0
            elif HEADING.match(line):
                ends[i] = _level(line)
        offset += len(line)
    _empty_sections(lines, kinds, removed, list(removed), ends)
    return _join(lines, kinds, removed)


def unowned_text(corpus):
    """1-based numbers of the lines that are prose outside every rule and generated range."""
    return [number for number, kind in enumerate(_classify(corpus)[1], 1) if kind == 'text']


def _classify(corpus):
    """Each line with its kind: rule, generated, heading, blank or text (outside a fence)."""
    data = corpus.artifact
    lines = data.splitlines(keepends=True)
    rule_at = {}
    for rule in corpus.rules:
        rule_at[rule.offset] = rule
    kinds, owners = [], []
    offset, current, end, fence = 0, None, 0, None
    for line in lines:
        if current is None and offset in rule_at:
            current, end = rule_at[offset].id, offset + rule_at[offset].length
        generated = any(start <= offset < start + length for start, length in corpus.generated)
        was_fenced = fence is not None
        if fence:
            if re.fullmatch(rb' {0,3}' + re.escape(fence[:1]) + rb'{' + str(len(fence)).encode() + rb',}[ \t]*\n',
                            line):
                fence = None
        else:
            opened = FENCE_OPEN.match(line)
            if opened:
                fence = opened.group(1)
        if current is not None:
            kinds.append('rule')
            owners.append(current)
        elif generated:
            kinds.append('generated')
            owners.append(None)
        elif was_fenced or fence:
            kinds.append('text')
            owners.append(None)
        elif HEADING.match(line):
            kinds.append('heading')
            owners.append(None)
        elif not line.strip():
            kinds.append('blank')
            owners.append(None)
        else:
            kinds.append('text')
            owners.append(None)
        offset += len(line)
        if current is not None and offset >= end:
            current = None
    return lines, kinds, owners


def _level(line):
    return len(HEADING.match(line).group(1))


def _empty_sections(lines, kinds, removed, lost, ends=None):
    """Remove each section that lost lines and keeps no rule line and no generated line.

    A section runs to the next heading of its level or above. `ends` gives further lines
    that close a section, each with the level it closes down to: a generated block's own
    headings, and its first line, which closes every section above it (level 0)."""
    ends = ends or {}
    for i, kind in enumerate(kinds):
        if kind != 'heading' or removed[i]:
            continue
        level = _level(lines[i])
        end = next((j for j in range(i + 1, len(lines))
                    if (_level(lines[j]) if kinds[j] == 'heading' else ends.get(j, 7)) <= level), len(lines))
        section = range(i + 1, end)
        if not any(lost[j] for j in section):
            continue
        if any(kinds[j] in ('rule', 'generated') and not removed[j] for j in section):
            continue
        for j in (i, *section):
            removed[j] = True


def _join(lines, kinds, removed):
    """Kept lines, with each blank run that a removal touched collapsed to one blank line."""
    out = []
    run = []                # kept blank lines since the last kept non-blank line
    touched = False         # a removed line since the last kept non-blank line
    for i, line in enumerate(lines):
        if removed[i]:
            touched = True
            continue
        if kinds[i] == 'blank':
            run.append(line)
            continue
        if run:
            out.extend(run if not touched else ([run[0]] if out else []))
        run, touched = [], False
        out.append(line)
    if run and not touched:
        out.extend(run)
    text = b''.join(out)
    if text:
        text = text.rstrip(b'\n') + b'\n' if text.endswith(b'\n') else text + b'\n'
    return text
