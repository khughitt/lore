"""Provenance assessment, warnings, supersession, and manifest v2 delivery."""
import json

import pytest

from ._world import (
    ROOT,
    RULE_A,
    RULE_B,
    add_args,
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

@pytest.mark.parametrize('removed', ['rule', 'clause'])
def test_review_retired_dependency_cannot_match_old_snapshot(world, removed):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    other = module.new_rule_record(RULE_B, 'Dependency', b'- Keep a dependency.\n')
    ref, sha = RULE_B, other['revisions'][0]['sha256']
    if removed == 'rule':
        other['state'] = 'retired'
    else:
        rev = other['revisions'][0]
        ref = 'clause:' + 'd' * 32
        sha = module.digest(b'dependency')
        rev['clauses'] = [dict(id=ref, text='dependency', offset=9, sha256=sha,
                               parent_sha256=rev['sha256'], overlaps=[])]
        other = module.refresh_rule(other, b'- Keep a replacement.\n', {ref: {'retire': True}})
        scans['other'] = module.scan_rules(marked(RULE_B, b'- Keep a replacement.\n'))
    ctx['instructions'].insert(1, dict(ref=ref, owner='lore', sha256=sha, reason=None))
    r['assessments'] = [assessment(r, ctx), assessment(r, ctx, 'effectiveness', 'e1')]
    for a in r['assessments']:
        a['instruction_dependencies']['items'].insert(0, dict(ref=ref, sha256=sha))
    records = {r['id']: r, RULE_B: other}
    module.validate_rule_set(records, scans, {})
    report = module.assess_rules(records, [ctx], scans)
    kinds = {f['kind'] for f in report['findings'] if f['subject'] == r['id']}
    assert {'currency-unverifiable', 'uncertain-applicability', 'untested-effectiveness'} <= kinds
    assert any(ref in d for d in report['contexts'][0]['diagnostics'])


@pytest.mark.parametrize('clause', [False, True])
def test_review_subject_order_against_dependencies(world, clause):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    if clause:
        r['revisions'][0]['clauses'] = clause_record(module)['revisions'][0]['clauses']
    a = assessment(r, ctx)
    if clause:
        c = r['revisions'][0]['clauses'][0]
        a['subject'] = dict(binding='revision', id=c['id'], sha256=c['sha256'])
    r['assessments'] = [a]
    target = json.loads(json.dumps(ctx))
    target['instructions'].insert(2, target['instructions'].pop(0))
    module.validate_rule_set({r['id']: r}, scans, {})
    report = module.assess_rules({r['id']: r}, [target], scans)
    assert 'stale-assessment' in finding_kinds(report)
    assert any('order' in d for f in report['findings'] for d in f['differences'])


@pytest.mark.parametrize('field', ['subject', 'quality'])
@pytest.mark.parametrize('target', ['missing-owner', 'missing-source', 'valid'])
def test_review_qualified_singular_sources(world, field, target):
    module = load_assembler(world)
    r = json.loads((ROOT / 'tests/fixtures/rule-provenance/historical-excerpt.json').read_bytes())
    other = module.new_rule_record(RULE_B, 'Source owner', b'- Keep evidence.\n')
    other['state'] = 'retired'
    other['sources'] = json.loads(json.dumps(r['sources']))
    ref = (RULE_B if target != 'missing-owner' else 'rule:' + 'f' * 32) + '#' + ('missing' if target == 'missing-source' else 'source-1')
    event = r['events'][0]
    if field == 'subject': event['subject']['source'] = ref
    else: event['claim']['evidence_quality'][0]['source'] = ref
    records = {r['id']: r, RULE_B: other}
    scans = {'core': module.scan_rules(marked(r['id'], r['revisions'][0]['text'].encode()))}
    if target == 'valid': module.validate_rule_set(records, scans, {})
    else:
        with pytest.raises(ValueError, match='reference'): module.validate_rule_set(records, scans, {})


@pytest.mark.parametrize('case', ['self-cycle', 'cycle', 'cross-kind', 'cross-subject', 'valid'])
def test_review_qualified_supersession(world, case):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    old = assessment(r, ctx)
    old['result']['verdict'] = 'not-applicable'
    new = assessment(r, ctx, 'effectiveness' if case == 'cross-kind' else 'applicability', 'a2')
    new['supersedes'] = [r['id'] + '#' + ('a2' if case == 'self-cycle' else 'a1')]
    if case == 'cycle': old['supersedes'] = [r['id'] + '#a2']
    if case == 'cross-subject':
        c = clause_record(module)['revisions'][0]['clauses'][0]
        r['revisions'][0]['clauses'] = [c]
        new['subject'] = dict(binding='revision', id=c['id'], sha256=c['sha256'])
    r['assessments'] = [old, new]
    if case != 'valid':
        with pytest.raises(ValueError, match='supersess|superseding'): module.validate_rule_set({r['id']: r}, scans, {})
    else:
        module.validate_rule_set({r['id']: r}, scans, {})
        assert 'uncertain-applicability' not in finding_kinds(module.assess_rules({r['id']: r}, [ctx], scans))


@pytest.mark.parametrize('case', ['valid', 'cycle', 'cross-kind', 'cross-subject', 'missing'])
def test_review_cross_record_supersession(world, case):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    c = clause_record(module)['revisions'][0]['clauses'][0]
    r['revisions'][0]['clauses'] = [c]
    other = json.loads(json.dumps(r)); other['id'] = RULE_B; other['state'] = 'retired'
    old = assessment(other, ctx)
    new = assessment(r, ctx, 'effectiveness' if case == 'cross-kind' else 'applicability')
    old['subject'] = new['subject'] = dict(binding='revision', id=c['id'], sha256=c['sha256'])
    old['result']['verdict'] = 'not-applicable'
    new['supersedes'] = [RULE_B + '#' + ('missing' if case == 'missing' else 'a1')]
    if case == 'cycle': old['supersedes'] = [RULE_A + '#a1']
    if case == 'cross-subject': old['subject'] = dict(binding='revision', id=RULE_B, sha256=other['revisions'][0]['sha256'])
    r['assessments'], other['assessments'] = [new], [old]
    records = {RULE_A: r, RULE_B: other}
    if case != 'valid':
        with pytest.raises(ValueError, match='supersess|superseding|reference'): module.validate_rule_set(records, scans, {})
    else:
        module.validate_rule_set(records, scans, {})
        report = module.assess_rules(records, [ctx], scans)
        assert not any(d['subject'] == c['id'] and d['kind'] == 'uncertain-applicability'
                       for f in report['findings'] for d in f['details'])


@pytest.mark.parametrize('stale', [False, True])
@pytest.mark.parametrize('qualified', [False, True])
@pytest.mark.parametrize('ident', ['a1', RULE_A + '#a1'])
def test_cross_record_finding_preserves_evidence_owner(world, stale, qualified, ident):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    c = clause_record(module)['revisions'][0]['clauses'][0]
    r['revisions'][0]['clauses'] = [c]
    r['sources'] = json.loads((ROOT / 'tests/fixtures/rule-provenance/historical-excerpt.json').read_bytes())['sources']
    other = json.loads(json.dumps(r)); other['id'] = RULE_B; other['state'] = 'retired'
    other['sources'][0]['locator']['reference'] = 'Different evidence from the retired owner.'
    a = assessment(other, ctx, ident=ident)
    a['subject'] = dict(binding='revision', id=c['id'], sha256=c['sha256'])
    a['result']['verdict'] = 'not-applicable'
    a['evidence'] = [RULE_A + '#source-1' if qualified else 'source-1']
    r['assessments'] = [assessment(r, ctx)]
    other['assessments'] = [a]
    records = {RULE_A: r, RULE_B: other}
    module.validate_rule_set(records, scans, {})
    if stale: ctx['model']['value'] = 'different-model'
    report = module.assess_rules(records, [ctx], scans)
    kind = 'stale-assessment' if stale else 'uncertain-applicability'
    detail = next(d for f in report['findings'] for d in f['details'] if d['subject'] == c['id'] and d['kind'] == kind)
    assert detail['evidence'] == [(RULE_A if qualified else RULE_B) + '#source-1']
    if stale: assert RULE_B + '#' + ident in detail['reason']


def test_local_assessment_id_with_separator_keeps_explicit_owner(world):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    ident = RULE_B + '#a1'
    r['assessments'] = [assessment(r, ctx, ident=ident)]
    module.validate_rule_set({RULE_A: r}, scans, {})
    ctx['model']['value'] = 'different-model'
    report = module.assess_rules({RULE_A: r}, [ctx], scans)
    finding = next(f for f in report['findings'] if f['kind'] == 'stale-assessment')
    assert finding['reason'] == 'Recorded judgment differs: ' + RULE_A + '#' + ident


@pytest.mark.parametrize('missing_from', ['target', 'observed'])
def test_missing_dependency_makes_subject_order_unknown_not_stale(world, missing_from):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    a = assessment(r, ctx)
    if missing_from == 'observed':
        a['context']['instructions'] = [i for i in a['context']['instructions'] if i['ref'] != 'guide']
    r['assessments'] = [a]
    target = json.loads(json.dumps(ctx))
    if missing_from == 'target':
        target['instructions'] = [i for i in target['instructions'] if i['ref'] != 'guide']
    module.validate_rule_set({r['id']: r}, scans, {})
    report = module.assess_rules({r['id']: r}, [target], scans)
    assert 'stale-assessment' not in finding_kinds(report)
    unverifiable = next(f for f in report['findings'] if f['kind'] == 'currency-unverifiable')
    assert 'subject and dependency order' in unverifiable['differences']


def test_cross_record_finding_order_is_independent_of_record_enumeration(world):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    c = clause_record(module)['revisions'][0]['clauses'][0]
    r['revisions'][0]['clauses'] = [c]
    r['sources'] = json.loads((ROOT / 'tests/fixtures/rule-provenance/historical-excerpt.json').read_bytes())['sources']
    other = json.loads(json.dumps(r)); other['id'] = RULE_B; other['state'] = 'retired'
    other['sources'][0]['locator']['reference'] = 'Retired owner evidence.'
    a_first = assessment(r, ctx, ident='a1')
    a_second = assessment(r, ctx, ident='a2')
    b_only = assessment(other, ctx, ident='b1')
    for item in (a_first, a_second, b_only):
        item['subject'] = dict(binding='revision', id=c['id'], sha256=c['sha256'])
        item['evidence'] = ['source-1']
    r['assessments'] = [a_second, a_first]
    other['assessments'] = [b_only]
    target = json.loads(json.dumps(ctx))
    target['model']['value'] = 'different-model'
    report_ab = module.assess_rules({RULE_A: r, RULE_B: other}, [target], scans)
    r_rev = json.loads(json.dumps(r)); r_rev['assessments'] = [a_first, a_second]
    report_ba = module.assess_rules({RULE_B: other, RULE_A: r_rev}, [target], scans)
    assert report_ab['findings'] == report_ba['findings']
    stale = next(f for f in report_ab['findings'] if f['kind'] == 'stale-assessment')
    assert stale['reason'] == 'Recorded judgment differs: ' + RULE_A + '#a1'
    assert [d['reason'] for d in stale['details']] == [
        'Recorded judgment differs: ' + RULE_A + '#a1',
        'Recorded judgment differs: ' + RULE_A + '#a2',
        'Recorded judgment differs: ' + RULE_B + '#b1',
    ]
    assert stale['details'][0]['evidence'] == ['source-1']
    assert stale['details'][2]['evidence'] == [RULE_B + '#source-1']


def test_provenance_coverage_reports_unannotated_fragments_in_json_and_human(world):
    # Generated lore fragment (current Projects shape) via CLI.
    json_result = invoke(world, 'provenance', '--json')
    assert json_result.returncode == 0, json_result.stderr
    report = json.loads(json_result.stdout)
    excluded = report['coverage']['excluded_fragments']
    assert len(excluded) == 1
    entry = excluded[0]
    assert entry['id'] == 'projects' and entry['owner'] == 'lore'
    assert entry['source'] == 'instructions/fragments/projects.md'
    assert entry['generated'] == 'tasks-resolve'
    assert 'generated' in entry['reason'] and 'outside rule annotation' in entry['reason']
    human_result = invoke(world, 'provenance')
    assert human_result.returncode == 0, human_result.stderr
    human = ' '.join(human_result.stdout.decode().split())
    assert 'fragment:projects' in human and 'tasks-resolve' in human and 'outside rule annotation' in human
    # Externally owned fragment (e.g. an external Ops Projects fragment) in catalog.
    module = load_assembler(world)
    external_catalog = {'fragments': [
        {'id': 'core', 'owner': 'lore', 'source': 'instructions/fragments/core.md'},
        {'id': 'projects', 'owner': 'ops', 'source': 'instructions/fragments/projects.md'},
    ]}
    ext_excluded = module.unannotated_fragments(external_catalog)
    assert ext_excluded == [{
        'id': 'projects', 'owner': 'ops', 'source': 'instructions/fragments/projects.md',
        'reason': 'externally owned by ops; fragment-addressed and outside rule annotation.',
    }]
    r, scans, ctx = judgment_world(module)
    ext_report = module.assess_rules({r['id']: r}, [ctx], scans, excluded_fragments=ext_excluded)
    assert ext_report['coverage']['excluded_fragments'] == ext_excluded
    ext_text = ' '.join(module.provenance_text(ext_report).split())
    assert 'fragment:projects' in ext_text and 'externally owned by ops' in ext_text and 'outside rule annotation' in ext_text


def test_warning_dimensions_and_reaffirmation(world):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    report = module.assess_rules({r['id']: r}, [ctx], scans)
    assert finding_kinds(report) == {'unknown-origin', 'uncertain-applicability', 'untested-effectiveness'}
    reaffirmed = json.loads((ROOT / 'tests/fixtures/rule-provenance/reaffirmed.json').read_bytes())
    r['sources'], r['events'] = reaffirmed['sources'], reaffirmed['events']
    report = module.assess_rules({r['id']: r}, [ctx], scans)
    assert 'unknown-origin' not in finding_kinds(report)
    assert report['history'][0]['subjects'][0]['origin'] == 'reaffirmed-current'
    assert report['history'][0]['subjects'][0]['historic_authorship'] == 'unknown'
    r['events'][0]['claim']['adoption']['target'] = dict(binding='scope', reference='task:example', revision=None, scope='Plan scope only.')
    assert 'unknown-origin' in finding_kinds(module.assess_rules({r['id']: r}, [ctx], scans))
    r['assessments'] = [assessment(r, ctx), assessment(r, ctx, 'effectiveness', 'e1')]
    report = module.assess_rules({r['id']: r}, [ctx], scans)
    assert finding_kinds(report) == {'unknown-origin'}  # Negative experiment is tested.
    negative = assessment(r, ctx, ident='a2'); negative['result']['verdict'] = 'not-applicable'
    r['assessments'].append(negative)
    assert 'uncertain-applicability' in finding_kinds(module.assess_rules({r['id']: r}, [ctx], scans))
    negative['supersedes'] = ['a1']
    negative['result']['verdict'] = 'applicable'
    assert 'uncertain-applicability' not in finding_kinds(module.assess_rules({r['id']: r}, [ctx], scans))
    changed = b'- Use clear conventional commits.\n'
    r = module.refresh_rule(r, changed, {})
    scans = {'core': module.scan_rules(marked(r['id'], changed))}
    ctx['instructions'][0]['sha256'] = module.digest(changed)
    assert 'stale-assessment' in finding_kinds(module.assess_rules({r['id']: r}, [ctx], scans))


@pytest.mark.parametrize('change,expected', [('model', 'stale-assessment'), ('harness', 'stale-assessment'),
    ('dependency', 'stale-assessment'), ('order', 'stale-assessment'), ('environment', 'stale-assessment'),
    ('unknown', 'currency-unverifiable'), ('absent-declaration', 'currency-unverifiable'),
    ('stale-snapshot', 'currency-unverifiable'), ('artifact', 'unassessed-context-drift')])
def test_context_dependencies_and_multiple_targets(world, change, expected):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    r['assessments'] = [assessment(r, ctx)]
    target = json.loads(json.dumps(ctx)); target['name'] = 'codex'
    if change == 'model': target['model']['value'] = 'model-b'
    elif change == 'harness': target['harness']['version'] = '2'
    elif change == 'dependency': target['instructions'][1]['sha256'] = '9' * 64
    elif change == 'order': target['instructions'][1:3] = reversed(target['instructions'][1:3])
    elif change == 'environment': target['environment']['sandbox']['value'] = 'shared'
    elif change == 'unknown': target['model'] = dict(value=None, reason='Not observable.')
    elif change == 'absent-declaration': r['assessments'][0]['instruction_dependencies'] = dict(items=[], rationale=None)
    elif change == 'stale-snapshot': target['instructions'][0]['sha256'] = '9' * 64
    else: target['instructions'][-1]['sha256'] = '9' * 64
    report = module.assess_rules({r['id']: r}, [ctx, target], scans)
    assert {c['name'] for c in report['contexts']} == {'claude', 'codex'}
    assert expected in finding_kinds(report, 'codex')
    if change == 'artifact':
        assert 'stale-assessment' not in finding_kinds(report, 'codex')
        assert 'uncertain-applicability' not in finding_kinds(report, 'codex')
    elif change != 'absent-declaration':
        assert 'stale-assessment' not in finding_kinds(report, 'claude')
    if expected == 'currency-unverifiable': assert 'uncertain-applicability' in finding_kinds(report, 'codex')
    assert report == module.assess_rules({r['id']: r}, [target, ctx], scans)


@pytest.mark.parametrize('authored', ['clause', 'container'])
@pytest.mark.parametrize('adopted', [None, 'clause', 'container'])
def test_warning_group_preserves_unresolved_dimensions(world, authored, adopted):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    r['revisions'][0]['clauses'] = clause_record(module)['revisions'][0]['clauses']
    clause = r['revisions'][0]['clauses'][0]
    subjects = dict(container=dict(binding='revision', id=r['id'], sha256=r['revisions'][0]['sha256']),
                    clause=dict(binding='revision', id=clause['id'], sha256=clause['sha256']))
    fixture = json.loads((ROOT / 'tests/fixtures/rule-provenance/reaffirmed.json').read_bytes())
    r['sources'] = fixture['sources']
    event = fixture['events'][0]
    event['subject'] = subjects[authored]
    event['kind'] = 'proposal'
    event['claim']['authorship'].update(actor='agent', basis='observed', role='wording')
    event['claim']['evidence_quality'][0]['quality'] = 'originating-request/proposal'
    event['claim']['adoption'] = dict(status='none-recovered', actor=None, target=None, evidence=[], covers_clauses=False)
    r['events'] = [event]
    if adopted:
        adoption = json.loads((ROOT / 'tests/fixtures/rule-provenance/reaffirmed.json').read_bytes())['events'][0]
        adoption.update(id='adoption', subject=subjects[adopted])
        adoption['claim']['adoption'].update(target=subjects[adopted], covers_clauses=False)
        r['events'].append(adoption)
    report = module.assess_rules({r['id']: r}, [ctx], scans)
    # Exercise the JSON projection as well as both human renderers.
    report = json.loads(module.manifest_bytes(report))
    groups = [f for f in report['findings'] if f['kind'] == 'unknown-origin']
    assert len(groups) == 1
    group = groups[0]
    unresolved = [name for name in subjects if name != adopted]
    assert {f['subject'] for f in group['details']} == {subjects[name]['id'] for name in unresolved}
    unknown_history = any(name != authored for name in unresolved)
    assert ('Historic authorship unresolved' in group['reason']) == unknown_history
    assert 'no evidenced exact-current human adoption' in group['reason']
    assert group['reason'] in module.provenance_text(report)
    assert group['reason'] in module.warning_summary(report, report, {r['id']})
    assert group['sha256'] == r['revisions'][0]['sha256']
    assert len(group['clauses']) == ('clause' in unresolved)
    assert group['evidence'] == [] and group['differences'] == []
    history = {s['subject']: s for s in report['history'][0]['subjects']}
    for name, subject in subjects.items():
        assert history[subject['id']]['historic_authorship'] == ('recorded' if name == authored else 'unknown')
        assert history[subject['id']]['current_adoption'] == (name == adopted)


def test_warning_output_is_bounded(world):
    module = load_assembler(world)
    records, raw = {}, b'## Rules\n\n'
    for n in range(100):
        rid = f'rule:{n:032x}'
        r = module.new_rule_record(rid, f'Rule {n}', f'- Rule {n}.\n'.encode())
        r['impact'] = dict(tier='high' if n % 2 else 'work', categories=[], reason='Fixture classification.')
        records[rid] = r; raw += marked(rid, r['revisions'][0]['text'].encode())
    report = module.assess_rules(records, [], {'core': module.scan_rules(raw)})
    assert len(report['contexts']) == 1
    assert report['contexts'][0]['diagnostics']
    assert report['coverage']['rules'] == 100
    initial = module.warning_summary(report, None, set(records))
    assert 'baseline unavailable' in initial and 'rule:' not in initial
    quiet = module.warning_summary(report, report, set())
    assert 'rule:' not in quiet and len(quiet.splitlines()) <= 3
    changed = module.warning_summary(report, report, set(records))
    details = [line for line in changed.splitlines() if 'rule:' in line]
    assert len(details) == 5
    assert all('untested-effectiveness' not in line for line in details)
    assert 'omitted' in changed


def test_warning_provenance_cli_filters_and_json(world):
    path = authoring_world(world)
    module = load_assembler(world)
    module.add_rule(world.root, add_args(module, 5, title='Second'))
    module.add_rule(world.root, add_args(module))
    result = invoke(world, 'provenance', '--json')
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report['coverage']['rules'] == 2
    result = invoke(world, 'provenance', '--json', '--tier', 'high')
    assert json.loads(result.stdout)['findings'] == []
    result = invoke(world, 'provenance', '--warning', 'unknown-origin')
    assert result.returncode == 0 and b'unknown-origin' in result.stdout
    assert b'untested-effectiveness' not in result.stdout


def test_reaffirmation_batch_and_clause_scope(world):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    fixture = json.loads((ROOT / 'tests/fixtures/rule-provenance/reaffirmed.json').read_bytes())
    r['sources'], r['events'] = fixture['sources'], fixture['events']
    clause = clause_record(module)['revisions'][0]['clauses'][0]
    r['revisions'][0]['clauses'] = [clause]
    report = module.assess_rules({r['id']: r}, [ctx], scans)
    assert 'unknown-origin' not in finding_kinds(report)
    r['events'][0]['claim']['adoption']['covers_clauses'] = False
    report = module.assess_rules({r['id']: r}, [ctx], scans)
    origin = next(f for f in report['findings'] if f['kind'] == 'unknown-origin')
    assert origin['subject'] == r['id'] and origin['clauses'][0]['subject'] == clause['id']
    assert origin['sha256'] == r['revisions'][0]['sha256']
    second = json.loads(json.dumps(r)); second['id'] = RULE_B
    second['revisions'][0]['clauses'] = []
    second['events'][0]['subject']['id'] = RULE_B
    second['events'][0]['claim']['adoption']['target']['id'] = RULE_B
    scans['other'] = module.scan_rules(marked(RULE_B, second['revisions'][0]['text'].encode()))
    ctx['instructions'].append(dict(ref=RULE_B, owner='lore', sha256=second['revisions'][0]['sha256'], reason=None))
    report = module.assess_rules({r['id']: r, RULE_B: second}, [ctx], scans)
    assert not any(f['subject'] == RULE_B and f['kind'] == 'unknown-origin' for f in report['findings'])


@pytest.mark.parametrize('case', ['extra-result', 'bad-case-hash', 'cross-kind-supersedes', 'cycle', 'self-container-dependency'])
def test_warning_claim_validation(world, case):
    module = load_assembler(world)
    r, scans, ctx = judgment_world(module)
    a = assessment(r, ctx)
    r['assessments'] = [a]
    if case == 'extra-result': a['result']['extra'] = True
    elif case == 'bad-case-hash':
        r['assessments'] = [assessment(r, ctx, 'effectiveness')]
        r['assessments'][0]['result']['cases'][0]['inputs']['artifact'] = 123
    elif case == 'cross-kind-supersedes':
        b = assessment(r, ctx, 'effectiveness', 'b'); b['supersedes'] = ['a1']; r['assessments'].append(b)
    elif case == 'cycle':
        b = assessment(r, ctx, ident='b'); b['supersedes'] = ['a1']; a['supersedes'] = ['b']; r['assessments'].append(b)
    else:
        c = clause_record(module)['revisions'][0]['clauses'][0]; r['revisions'][0]['clauses'] = [c]
        a['subject'] = dict(binding='revision', id=c['id'], sha256=c['sha256'])
        a['instruction_dependencies']['items'].append(dict(ref=r['id'], sha256=r['revisions'][0]['sha256']))
    with pytest.raises(ValueError): module.validate_rule(r)
    if case == 'extra-result':
        with pytest.raises(ValueError): module.validate_schema(r, module.rule_schemas()['rule'], 'rule')


def test_rule_manifest_delivery_and_evidence_independence(world):
    assert build(world).returncode == 0
    artifact, raw = outputs(world)
    assert artifact == world.initial
    manifest = json.loads(raw)
    assert manifest['version'] == 2
    module = load_assembler(world)
    for fragment in manifest['fragments']:
        owner = world.root if fragment['owner'] == 'lore' else world.ops
        source = (owner / fragment['source']).read_bytes()
        assert fragment['sha256'] == module.digest(source)
        assert fragment['rendered_sha256'] == module.digest(artifact[fragment['offset']:fragment['offset'] + fragment['length']])
        for rule in fragment['rules']:
            data = artifact[rule['offset']:rule['offset'] + rule['length']]
            assert module.digest(data) == rule['sha256']
            record = json.loads((world.root / rule['record']).read_bytes())
            assert record['id'] == rule['id']
            record['purpose'] = dict(text='Paraphrase: fixture evidence grew.', basis='inferred', sources=[])
            (world.root / rule['record']).write_bytes(module.manifest_bytes(record))
    assert build(world, 'check').returncode == 0
    assert build(world).returncode == 0
    assert outputs(world) == (artifact, raw)


@pytest.mark.parametrize('kind', ['record', 'schema', 'exclusion'])
def test_rule_manifest_staged_views(world, kind):
    module = load_assembler(world)
    if kind == 'record':
        path = next((world.root / 'instructions/rules').glob('*.json'))
    elif kind == 'schema': path = world.root / 'instructions/schemas/rule.json'
    else:
        path = world.root / 'instructions/rules/exclusions/core.json'; path.parent.mkdir(exist_ok=True)
        path.write_bytes(module.manifest_bytes(dict(schema=1, fragment='core', entries=[])))
    commit_pair(world)
    valid = path.read_bytes()
    path.write_bytes(b'{}\n')
    git(world.root, 'add', str(path))
    path.write_bytes(valid)
    result = build(world, 'check')
    assert result.returncode == 1, result.stdout
    git(world.root, 'reset', '--', str(path))
    if kind == 'record':
        data = json.loads(valid); data['title'] += ' revised'; valid = module.manifest_bytes(data)
    elif kind == 'schema': valid += b'\n'
    else: valid += b'\n'
    path.write_bytes(valid)
    git(world.root, 'add', str(path))
    path.write_bytes(b'invalid disk')
    assert build(world, 'check').returncode == 0
    assert build(world, 'check', '--working-tree').returncode == 1


@pytest.mark.parametrize('kind', ['record', 'schema', 'exclusion'])
@pytest.mark.parametrize('operation', ['delete', 'rename'])
def test_rule_manifest_staged_deletion(world, kind, operation):
    module = load_assembler(world)
    if kind == 'record': path = next((world.root / 'instructions/rules').glob('*.json'))
    elif kind == 'schema': path = world.root / 'instructions/schemas/rule.json'
    else:
        source = world.root / 'instructions/fragments/core.md'
        source.write_bytes(source.read_bytes() + b'Connective prose.\n')
        path = world.root / 'instructions/rules/exclusions/core.json'; path.parent.mkdir(exist_ok=True)
        path.write_bytes(module.manifest_bytes(dict(schema=1, fragment='core', entries=[dict(text='Connective prose.\n', reason='Fixture connection only.')])))
    commit_pair(world)
    before = path.read_bytes()
    if operation == 'delete': git(world.root, 'rm', str(path))
    else: git(world.root, 'mv', str(path), str(path) + '.renamed')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(before)
    result = build(world, 'check')
    assert result.returncode == 1, result.stdout


def test_rule_manifest_diagnoses_unmarked_and_stale(world):
    commit_pair(world)
    source = world.root / 'instructions/fragments/core.md'
    before = source.read_bytes()
    source.write_bytes(before + b'- New obligation.\n')
    result = build(world, 'check')
    assert result.returncode == 1 and b'add-rule' in result.stderr and b'exclusion' in result.stderr and b'line' in result.stderr
    source.write_bytes(before.replace(b'Composition', b'Compose'))
    git(world.root, 'add', str(source))
    result = build(world, 'check')
    assert result.returncode == 1
    assert all(word in result.stderr for word in [b'core.md', b'unstage', b'keeping', b'refresh', b'inspect', b'restage'])


def test_rule_manifest_version_and_head_catalog_authority(world):
    commit_pair(world)
    path = world.root / 'instructions/AGENTS.manifest.json'
    data = json.loads(path.read_bytes()); data['version'] = 1; path.write_text(json.dumps(data))
    assert build(world, 'check', '--working-tree').returncode == 1
    git(world.root, 'add', str(path)); git(world.root, 'commit', '-qm', 'test: obsolete committed manifest')
    assert build(world, 'render').returncode == 0
    assert build(world).returncode == 0
    catalog = world.root / 'instructions/assembly.toml'; catalog.write_text(catalog.read_text().replace('classification = "mandatory"', 'classification = "adaptable"', 1))
    assert b'mandatory' in build(world).stderr
