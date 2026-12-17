"""Published provenance corrections: DAG validation, tip resolution, conflicts, and CLI history."""
from copy import deepcopy
import json
import tomllib

import pytest

from ._world import (
    ROOT,
    RULE_A,
    RULE_B,
    assessment,
    authoring_world,
    build,
    clause_record,
    commit_pair,
    finding_kinds,
    git,
    invoke,
    judgment_world,
    load_assembler,
    marked,
    outputs,
)

def correction_event(record, ident, target, dimension='authorship', action='withdraw', supersedes=()):
    owner, local = (target.split('#', 1) if '#' in target else (record['id'], target))
    assert owner == record['id']
    event = deepcopy(next(e for e in record['events'] if e['id'] == local))
    event.update(id=ident, kind='correction', predecessors=[target],
                 correction=dict(target=target, dimension=dimension, action=action,
                                 reason='Synthetic evidence corrects this component.', supersedes=list(supersedes)))
    event['claim']['authorship'].update(actor='unknown', basis='unknown', statement='Correction only; no new authorship claim.')
    event['claim']['adoption'] = dict(status='none-recovered', actor=None, target=None, evidence=[], covers_clauses=False)
    return event


@pytest.mark.parametrize('case', ['valid', 'restore', 'adoption', 'missing-payload', 'ordinary-payload',
    'extra-key', 'bad-dimension', 'bad-action', 'empty-reason', 'blank-reason', 'empty-evidence',
    'positive-author', 'author-basis', 'positive-adoption', 'adoption-actor', 'adoption-target',
    'adoption-evidence', 'adoption-coverage'])
def test_correction_payload_contract(world, case):
    module = load_assembler(world)
    r = json.loads((ROOT / 'tests/fixtures/rule-provenance/reaffirmed.json').read_bytes())
    c = correction_event(r, 'c1', 'event-1'); r['events'].append(c)
    if case == 'restore': c['correction']['action'] = 'restore'
    elif case == 'adoption': c['correction']['dimension'] = 'adoption'
    elif case == 'missing-payload': del c['correction']
    elif case == 'ordinary-payload': c['kind'] = 'appearance'
    elif case == 'extra-key': c['correction']['extra'] = True
    elif case == 'bad-dimension': c['correction']['dimension'] = 'purpose'
    elif case == 'bad-action': c['correction']['action'] = 'replace'
    elif case == 'empty-reason': c['correction']['reason'] = ''
    elif case == 'blank-reason': c['correction']['reason'] = '   '
    elif case == 'empty-evidence': c['evidence'] = []
    elif case == 'positive-author': c['claim']['authorship']['actor'] = 'agent'
    elif case == 'author-basis': c['claim']['authorship']['basis'] = 'observed'
    elif case == 'positive-adoption': c['claim']['adoption']['status'] = 'inferred-only'
    elif case == 'adoption-actor': c['claim']['adoption']['actor'] = 'human'
    elif case == 'adoption-target': c['claim']['adoption']['target'] = deepcopy(c['subject'])
    elif case == 'adoption-evidence': c['claim']['adoption']['evidence'] = ['source-1']
    elif case == 'adoption-coverage': c['claim']['adoption']['covers_clauses'] = True
    if case in ('valid', 'restore', 'adoption'): module.validate_rule(r)
    else:
        with pytest.raises(ValueError): module.validate_rule(r)


@pytest.mark.parametrize('case', ['local', 'qualified', 'separator', 'unavailable', 'missing-target',
    'foreign-target', 'correction-target', 'subject', 'historical-subject', 'predecessor',
    'duplicate-predecessor', 'duplicate-supersedes', 'missing-supersedes', 'foreign-supersedes',
    'self', 'cycle', 'cross-dimension', 'cross-target', 'missing-source'])
def test_correction_reference_validation(world, case):
    module = load_assembler(world)
    name = 'historical-excerpt' if case == 'historical-subject' else 'reaffirmed'
    r = json.loads((ROOT / f'tests/fixtures/rule-provenance/{name}.json').read_bytes())
    target = 'event-1'
    if case == 'separator':
        r['events'][0]['id'] = RULE_B + '#origin'
        target = RULE_A + '#' + r['events'][0]['id']
    c1 = correction_event(r, 'c1', target); r['events'].append(c1)
    c2 = correction_event(r, 'c2', target, action='restore', supersedes=['c1']); r['events'].append(c2)
    if case == 'qualified':
        c2['correction']['target'] = RULE_A + '#' + target
        c2['predecessors'] = [RULE_A + '#' + target]
        c2['correction']['supersedes'] = [RULE_A + '#c1']
    elif case == 'unavailable': r['sources'][0]['access'] = 'unavailable'
    elif case == 'missing-target': c2['correction']['target'] = 'missing'
    elif case == 'foreign-target': c2['correction']['target'] = RULE_B + '#event-1'
    elif case == 'correction-target': c2['correction']['target'] = 'c1'; c2['predecessors'] = ['c1']
    elif case == 'subject': c2['subject'] = dict(binding='revision', id=r['revisions'][0]['clauses'][0]['id'], sha256=r['revisions'][0]['clauses'][0]['sha256'])
    elif case == 'historical-subject': c2['subject']['excerpt_sha256'] = '9' * 64
    elif case == 'predecessor': c2['predecessors'] = []
    elif case == 'duplicate-predecessor': c2['predecessors'] = [target, RULE_A + '#' + target]
    elif case == 'duplicate-supersedes': c2['correction']['supersedes'] = ['c1', RULE_A + '#c1']
    elif case == 'missing-supersedes': c2['correction']['supersedes'] = ['missing']
    elif case == 'foreign-supersedes': c2['correction']['supersedes'] = [RULE_B + '#c1']
    elif case == 'self': c2['correction']['supersedes'] = ['c2']
    elif case == 'cycle': c1['correction']['supersedes'] = ['c2']
    elif case == 'cross-dimension': c2['correction']['dimension'] = 'adoption'
    elif case == 'cross-target':
        other = deepcopy(r['events'][0]); other['id'] = 'other'; r['events'].append(other)
        c2['correction']['target'] = 'other'; c2['predecessors'] = ['other']
    elif case == 'missing-source': c2['evidence'] = ['missing']
    r['events'].reverse()  # Forward references must not depend on event-array order.
    if case in ('local', 'qualified', 'separator', 'unavailable'): module.validate_rule(r)
    else:
        with pytest.raises(ValueError): module.validate_rule(r)


@pytest.mark.parametrize('verdict', ['accepted', 'rejected', 'authorized-scope'])
def test_correction_selected_set_and_approval(world, verdict):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    fixture = json.loads((ROOT / 'tests/fixtures/rule-provenance/reaffirmed.json').read_bytes())
    r['sources'], r['events'] = fixture['sources'], fixture['events']
    r['events'].append(correction_event(r, 'c1', 'event-1'))
    r['events'].append(correction_event(r, 'c2', 'event-1', supersedes=[RULE_A + '#c1']))
    first = assessment(r, ctx); second = assessment(r, ctx, ident='a2'); second['supersedes'] = [RULE_A + '#a1']
    approval = assessment(r, ctx, 'approval', 'approval'); approval['result']['verdict'] = verdict
    if verdict == 'authorized-scope': approval['result']['target'] = dict(binding='scope', reference='task:fixture', revision=None, scope='Named task only.')
    r['assessments'] = [first, second, approval]
    module.validate_rule_set({r['id']: r}, scans, {})


def installed_correction_record(world):
    module = load_assembler(world)
    catalog = (world.root / 'instructions/assembly.toml').read_text()
    source = authoring_world(world)
    projects = next(b for b in catalog.split('\n[[fragments]]\n')[1:] if tomllib.loads('[[fragments]]\n' + b)['fragments'][0]['id'] == 'projects')
    catalog_path = world.root / 'instructions/assembly.toml'
    catalog_path.write_text(catalog_path.read_text() + '\n[[fragments]]\n' + projects)
    r = json.loads((ROOT / 'tests/fixtures/rule-provenance/reaffirmed.json').read_bytes())
    source.write_bytes(b'## Rules\n\n' + marked(r['id'], r['revisions'][0]['text'].encode()))
    path = world.root / module.record_path(r['id']); path.parent.mkdir()
    path.write_bytes(module.manifest_bytes(r))
    git(world.root, 'add', 'instructions')
    git(world.root, 'commit', '-q', '-m', 'test: prepare correction fixture')
    commit_pair(world)
    return module, r, path


def test_staged_correction_validation(world):
    module, r, path = installed_correction_record(world)
    before = outputs(world)
    r['events'].append(correction_event(r, 'c1', 'event-1'))
    valid = module.manifest_bytes(r)
    r['events'][-1]['evidence'] = ['missing']
    path.write_bytes(module.manifest_bytes(r)); git(world.root, 'add', str(path))
    path.write_bytes(valid)
    assert build(world, 'check').returncode == 1
    assert outputs(world) == before
    git(world.root, 'add', str(path))
    assert build(world, 'check').returncode == 0
    path.write_text('invalid disk bytes')
    assert build(world, 'check').returncode == 0


def test_correction_only_sidecar_preserves_delivery(world):
    module, r, path = installed_correction_record(world)
    before = outputs(world)
    _, scans = module.local_scans(world.root)
    subjects = module.current_subjects(module.read_rule_set(world.root), scans)
    assert set(subjects) == {RULE_A, r['revisions'][0]['clauses'][0]['id']}
    r['events'].append(correction_event(r, 'c1', 'event-1'))
    path.write_bytes(module.manifest_bytes(r)); git(world.root, 'add', str(path))
    assert build(world, 'check').returncode == 0
    assert build(world).returncode == 0
    assert outputs(world) == before
    _, scans = module.local_scans(world.root)
    assert module.current_subjects(module.read_rule_set(world.root), scans) == subjects


def correction_world(module):
    r, scans, ctx = judgment_world(module)
    fixture = json.loads((ROOT / 'tests/fixtures/rule-provenance/reaffirmed.json').read_bytes())
    r['sources'] = fixture['sources']
    author = deepcopy(fixture['events'][0]); author.update(id='origin-1', kind='proposal')
    author['claim']['authorship'].update(actor='agent', basis='observed', role='wording', statement='Synthetic observed agent wording.')
    author['claim']['evidence_quality'][0]['quality'] = 'originating-request/proposal'
    author['claim']['adoption'] = dict(status='none-recovered', actor=None, target=None, evidence=[], covers_clauses=False)
    adoption = deepcopy(fixture['events'][0]); adoption['id'] = 'adoption-1'
    adoption['claim']['adoption']['covers_clauses'] = False
    r['events'] = [author, adoption]
    return r, scans, ctx


def correction_report(module, r, scans, ctx):
    report = module.assess_rules({r['id']: r}, [ctx], scans)
    history = next(h for h in report['history'] if h['id'] == r['id'])
    subjects = {s['subject']: s for s in history['subjects']}
    return report, history, subjects


def test_correction_authorship_withdrawal(world):
    module = load_assembler(world); r, scans, ctx = correction_world(module)
    r['events'].append(correction_event(r, 'withdraw-origin', 'origin-1'))
    before = deepcopy(r)
    report, history, subjects = correction_report(module, r, scans, ctx)
    assert subjects[RULE_A] == dict(subject=RULE_A, historic_authorship='unknown', current_adoption=True, origin='reaffirmed-current')
    rows = {e['event']: e for e in history['event_contributions']}
    assert rows['origin-1']['authorship'] == dict(state='withdrawn', corrections=[RULE_A + '#withdraw-origin'], tips=[RULE_A + '#withdraw-origin'])
    assert rows['origin-1']['adoption'] == dict(state='active', corrections=[], tips=[])
    assert 'unknown-origin' not in finding_kinds(report)
    assert history['events'] == before['events'] and history['sources'] == before['sources']
    assert r == before


def test_correction_adoption_withdrawal(world):
    module = load_assembler(world); r, scans, ctx = correction_world(module)
    r['events'].append(correction_event(r, 'withdraw-adoption', 'adoption-1', 'adoption'))
    report, _, subjects = correction_report(module, r, scans, ctx)
    assert subjects[RULE_A]['historic_authorship'] == 'recorded'
    assert subjects[RULE_A]['current_adoption'] is False
    assert 'unknown-origin' in finding_kinds(report)
    other = deepcopy(r['events'][1]); other['id'] = 'adoption-2'; r['events'].append(other)
    report, _, subjects = correction_report(module, r, scans, ctx)
    assert subjects[RULE_A]['current_adoption'] is True
    assert 'unknown-origin' not in finding_kinds(report)


@pytest.mark.parametrize('dimension,event_id,other_id', [('authorship', 'origin-1', 'origin-2'), ('adoption', 'adoption-1', 'adoption-2')])
def test_correction_shared_source_isolation(world, dimension, event_id, other_id):
    module = load_assembler(world); r, scans, ctx = correction_world(module)
    other = deepcopy(next(e for e in r['events'] if e['id'] == event_id)); other['id'] = other_id
    r['events'].append(other)
    r['events'].append(correction_event(r, 'withdraw-first', event_id, dimension))
    before = deepcopy(r)
    _, history, subjects = correction_report(module, r, scans, ctx)
    rows = {e['event']: e for e in history['event_contributions']}
    assert rows[event_id][dimension]['state'] == 'withdrawn'
    assert rows[other_id][dimension] == dict(state='active', corrections=[], tips=[])
    assert subjects[RULE_A]['historic_authorship'] == 'recorded' and subjects[RULE_A]['current_adoption'] is True
    assert r == before and history['sources'] == before['sources']


@pytest.mark.parametrize('covers', [False, True])
def test_correction_clause_isolation(world, covers):
    module = load_assembler(world); r, scans, ctx = correction_world(module)
    clause = clause_record(module)['revisions'][0]['clauses'][0]
    sibling = dict(id='clause:' + 'd' * 32, text='Use', offset=2, sha256=module.digest(b'Use'), parent_sha256=r['revisions'][0]['sha256'], overlaps=[])
    r['revisions'][0]['clauses'] = [clause, sibling]
    r['events'][0]['subject'] = dict(binding='revision', id=clause['id'], sha256=clause['sha256'])
    r['events'][1]['claim']['adoption']['covers_clauses'] = covers
    r['events'].append(correction_event(r, 'withdraw-clause', 'origin-1'))
    _, _, subjects = correction_report(module, r, scans, ctx)
    assert set(subjects) == {RULE_A, clause['id'], sibling['id']}
    assert all(s['historic_authorship'] == 'unknown' for s in subjects.values())
    assert subjects[RULE_A]['current_adoption'] is True
    assert subjects[clause['id']]['current_adoption'] is covers
    assert subjects[sibling['id']]['current_adoption'] is covers


@pytest.mark.parametrize('actions,expected,tips', [([], 'active', []),
    ([('a', 'withdraw', [])], 'withdrawn', ['a']), ([('a', 'restore', [])], 'active', ['a']),
    ([('a', 'withdraw', []), ('b', 'withdraw', [])], 'withdrawn', ['a', 'b']),
    ([('a', 'restore', []), ('b', 'restore', [])], 'active', ['a', 'b']),
    ([('a', 'withdraw', []), ('b', 'restore', [])], 'conflicted', ['a', 'b']),
    ([('a', 'withdraw', []), ('b', 'restore', ['a']), ('c', 'withdraw', ['b'])], 'withdrawn', ['c'])])
@pytest.mark.parametrize('reverse', [False, True])
def test_correction_tip_table(world, actions, expected, tips, reverse):
    module = load_assembler(world); r, scans, ctx = correction_world(module)
    for n, (ident, action, supersedes) in enumerate(actions):
        e = correction_event(r, ident, 'origin-1', action=action, supersedes=supersedes)
        e['recorded_at'] = f'2026-10-{20-n:02d}T00:00:00Z'  # The later correction has an older timestamp.
        r['events'].append(e)
    if reverse: r['events'].reverse()
    before = deepcopy(r)
    _, history, subjects = correction_report(module, r, scans, ctx)
    rows = module.event_contributions(r)
    assert rows['origin-1']['authorship'] == dict(state=expected, corrections=sorted(RULE_A + '#' + a[0] for a in actions), tips=[RULE_A + '#' + t for t in tips])
    assert list(rows) == ['adoption-1', 'origin-1']
    assert [e['event'] for e in history['event_contributions']] == list(rows)
    assert subjects[RULE_A]['historic_authorship'] == ('recorded' if expected == 'active' else 'unknown')
    assert subjects[RULE_A]['current_adoption'] is True
    assert r == before


@pytest.mark.parametrize('action,expected', [('restore', 'active'), ('withdraw', 'conflicted')])
def test_correction_partial_resolution(world, action, expected):
    module = load_assembler(world); r, scans, ctx = correction_world(module)
    for ident, mode, supers in [('a', 'withdraw', []), ('b', 'restore', []), ('c', action, [RULE_A + '#a'])]:
        r['events'].append(correction_event(r, ident, 'origin-1', action=mode, supersedes=supers))
    correction_report(module, r, scans, ctx)
    assert module.event_contributions(r)['origin-1']['authorship']['state'] == expected
    assert module.event_contributions(r)['origin-1']['authorship']['tips'] == [RULE_A + '#b', RULE_A + '#c']
    r['events'].append(correction_event(r, 'd', 'origin-1', supersedes=['b', 'c']))
    correction_report(module, r, scans, ctx)
    assert module.event_contributions(r)['origin-1']['authorship'] == dict(state='withdrawn', corrections=[RULE_A + '#' + c for c in 'abcd'], tips=[RULE_A + '#d'])


@pytest.mark.parametrize('case', ['agent', 'scope', 'inferred', 'old-hash', 'quality', 'unknown'])
def test_correction_restore_qualifications(world, case):
    module = load_assembler(world); r, scans, ctx = correction_world(module)
    author, adoption = r['events']
    dimension, target = ('authorship', 'origin-1') if case in ('quality', 'unknown') else ('adoption', 'adoption-1')
    if case == 'agent': adoption['claim']['adoption']['actor'] = 'agent'
    elif case == 'scope': adoption['claim']['adoption']['target'] = dict(binding='scope', reference='task:fixture', revision=None, scope='Scope only.')
    elif case == 'inferred': adoption['claim']['adoption']['status'] = 'inferred-only'
    elif case == 'quality': author['claim']['evidence_quality'][0]['quality'] = 'first-known-appearance'
    elif case == 'unknown': author['claim']['authorship'].update(actor='unknown', basis='unknown')
    elif case == 'old-hash':
        text = b'- Use clear conventional commits.\n'
        r = module.refresh_rule(r, text, {})
        scans = {'core': module.scan_rules(marked(RULE_A, text))}
        ctx['instructions'][0]['sha256'] = module.digest(text)
    r['events'].append(correction_event(r, 'withdraw', target, dimension))
    r['events'].append(correction_event(r, 'restore', target, dimension, 'restore', ['withdraw']))
    _, _, subjects = correction_report(module, r, scans, ctx)
    assert module.event_contributions(r)[target][dimension]['state'] == 'active'
    if dimension == 'authorship': assert subjects[RULE_A]['historic_authorship'] == 'unknown'
    else: assert subjects[RULE_A]['current_adoption'] is False


def test_correction_ordinary_history(world):
    module = load_assembler(world); r, scans, ctx = correction_world(module)
    _, history, subjects = correction_report(module, r, scans, ctx)
    assert subjects[RULE_A] == dict(subject=RULE_A, historic_authorship='recorded', current_adoption=True, origin='recorded')
    assert all(e[d] == dict(state='active', corrections=[], tips=[]) for e in history['event_contributions'] for d in ('authorship', 'adoption'))
    r['events'] = [r['events'][1]]
    _, history, subjects = correction_report(module, r, scans, ctx)
    assert subjects[RULE_A]['historic_authorship'] == 'unknown'
    assert subjects[RULE_A]['origin'] == 'reaffirmed-current'


def add_correction_conflict(r, target='origin-1', dimension='authorship', prefix='conflict'):
    for action in ('withdraw', 'restore'):
        r['events'].append(correction_event(r, prefix + '-' + action, target, dimension, action))


@pytest.mark.parametrize('binding', ['current', 'historical-clause', 'retired'])
@pytest.mark.parametrize('reverse', [False, True])
def test_correction_warning_dimensions(world, binding, reverse):
    module = load_assembler(world); r, scans, ctx = correction_world(module)
    clause = clause_record(module)['revisions'][0]['clauses'][0]
    if binding == 'current':
        r['revisions'][0]['clauses'] = [clause]
        r['events'][0]['subject'] = dict(binding='revision', id=clause['id'], sha256=clause['sha256'])
    else:
        historical = json.loads((ROOT / 'tests/fixtures/rule-provenance/historical-excerpt.json').read_bytes())['events'][0]['subject']
        historical['id'] = clause['id']; r['events'][0]['subject'] = historical
    if binding == 'retired': r['state'] = 'retired'; scans = {}
    independent = deepcopy(r['events'][1]); independent['id'] = 'independent-adoption'; r['events'].append(independent)
    add_correction_conflict(r)
    add_correction_conflict(r, 'adoption-1', 'adoption', 'adoption-conflict')
    if reverse: r['events'].reverse()
    before = deepcopy(r)
    other = deepcopy(ctx); other['name'] = 'codex'
    report = module.assess_rules({RULE_A: r}, [ctx, other], scans)
    groups = [f for f in report['findings'] if f['kind'] == 'conflicting-correction']
    assert len(groups) == 2 and {g['context'] for g in groups} == {'claude', 'codex'}
    for group in groups:
        assert group['subject'] == RULE_A
        assert not {'dimension', 'target_event', 'bound_subject', 'corrections', 'tips'} & group.keys()
        assert group['sha256'] == (None if binding == 'retired' else r['revisions'][0]['sha256'])
        assert group['differences'] == ['adoption', 'authorship']
        assert group['reason'].count('adoption') == group['reason'].count('authorship') == 1
        assert group['evidence'] == [RULE_A + '#source-1']
        assert len(group['details']) == 2 and len(group['clauses']) == 1
        by_dim = {d['dimension']: d for d in group['details']}
        d = by_dim['authorship']
        assert d['subject'] == clause['id'] and d['target_event'] == RULE_A + '#origin-1'
        assert d['bound_subject'] == next(e for e in before['events'] if e['id'] == 'origin-1')['subject']
        assert d['sha256'] == (clause['sha256'] if binding == 'current' else None)
        assert d['tips'] == [RULE_A + '#conflict-restore', RULE_A + '#conflict-withdraw']
        assert d['corrections'] == d['tips']
        assert by_dim['adoption']['bound_subject']['sha256'] == r['revisions'][0]['sha256']
    assert r == before


def test_correction_cli_history(world):
    module, _, path = installed_correction_record(world)
    r, _, _ = correction_world(module)
    add_correction_conflict(r)
    r['events'].append(correction_event(r, 'withdraw-adoption', 'adoption-1', 'adoption'))
    r['events'].append(correction_event(r, 'restore-adoption', 'adoption-1', 'adoption', 'restore', ['withdraw-adoption']))
    path.write_bytes(module.manifest_bytes(r))
    result = invoke(world, 'provenance', '--json')
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    kinds = {f['kind'] for f in report['findings'] if f['subject'] == RULE_A}
    assert 'conflicting-correction' in kinds and 'unknown-origin' not in kinds
    history = next(h for h in report['history'] if h['id'] == RULE_A)
    assert history['subjects'][0]['historic_authorship'] == 'unknown'
    assert history['subjects'][0]['current_adoption'] is True
    assert history['events'] == r['events'] and history['sources'] == r['sources']
    rows = {e['event']: e for e in history['event_contributions']}
    assert rows['origin-1']['authorship']['state'] == 'conflicted'
    assert rows['adoption-1']['adoption']['state'] == 'active'
    filtered = invoke(world, 'provenance', '--warning', 'conflicting-correction', '--json')
    assert filtered.returncode == 0, filtered.stderr
    data = json.loads(filtered.stdout)
    assert finding_kinds(data) == {'conflicting-correction'} and data['history'] == report['history']
    human = invoke(world, 'provenance', '--warning', 'conflicting-correction')
    assert human.returncode == 0, human.stderr
    text = human.stdout.decode()
    assert 'authorship: conflicted' in text and 'adoption: active' in text
    assert RULE_A + '#conflict-withdraw' in text and RULE_A + '#restore-adoption' in text
    r['events'].append(correction_event(r, 'final-withdrawal', 'adoption-1', 'adoption', supersedes=['restore-adoption']))
    path.write_bytes(module.manifest_bytes(r))
    text = invoke(world, 'provenance').stdout.decode()
    assert 'adoption: withdrawn' in text and RULE_A + '#final-withdrawal' in text


def test_correction_warning_output(world):
    module = load_assembler(world)
    records, raw = {}, b'## Rules\n\n'
    for n in range(7):
        r, _, _ = correction_world(module); r['id'] = f'rule:{n:032x}'
        for e in r['events']:
            e['subject']['id'] = r['id']
            if e['claim']['adoption']['target']: e['claim']['adoption']['target']['id'] = r['id']
        add_correction_conflict(r)
        records[r['id']] = r; raw += marked(r['id'], r['revisions'][0]['text'].encode())
    scans = {'core': module.scan_rules(raw)}
    def conflicts():
        report = module.assess_rules(records, [], scans)
        report['findings'] = [f for f in report['findings'] if f['kind'] == 'conflicting-correction']
        return report
    before = conflicts()
    assert len(before['findings']) == 7
    quiet = module.warning_summary(before, before, set())
    assert 'rule:' not in quiet
    changed = module.warning_summary(before, before, set(records))
    assert len([l for l in changed.splitlines() if 'rule:' in l]) == 5
    assert '2 details omitted' in changed
    for r in records.values(): add_correction_conflict(r, 'adoption-1', 'adoption', 'adopt')
    after = conflicts()
    worse = module.warning_summary(after, before, set())
    assert 'rule:' in worse and 'adoption' in worse
    for r in records.values(): r['impact']['tier'] = 'low'
    low = conflicts()
    assert 'rule:' not in module.warning_summary(low, dict(before, findings=[]), set())
    assert 'rule:' in module.warning_summary(low, low, set(records))
