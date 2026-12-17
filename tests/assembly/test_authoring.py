"""Authoring CLI add-rule, refresh, resume/partial retry, selectors, and git-pilot workflow."""
import json
import re

import pytest

from ._world import (
    CLAUSE_A,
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

def test_add_rule_skeleton_and_relations(world):
    path = authoring_world(world)
    old = path.read_bytes()
    result = invoke(world, 'add-rule', 'core', '--start-line', '3', '--end-line', '3', '--title', 'First')
    assert result.returncode == 0, result.stderr
    rid = re.search(rb'rule:[0-9a-f]{32}', result.stdout)[0].decode()
    module = load_assembler(world)
    scan = module.scan_rules(path.read_bytes())
    assert scan['rendered'] == old
    records = module.read_rule_set(world.root)
    assert records[rid] == module.new_rule_record(rid, 'First', b'- First intent.\n')
    before = json.dumps(records, sort_keys=True)
    module.add_rule(world.root, add_args(module, 7, split_from=rid, title='Second'))
    records = module.read_rule_set(world.root)
    second = next(r for r in records.values() if r['id'] != rid)
    assert second['relations'] == [{'kind': 'split_from', 'targets': [rid]}]
    assert json.dumps({rid: records[rid]}, sort_keys=True) == before
    with pytest.raises(ValueError): module.add_rule(world.root, add_args(module, 4))
    assert not git(world.root, 'diff', '--cached', '--name-only')


@pytest.mark.parametrize('extra', [['--split-from', RULE_B], ['--split-from', RULE_A, '--merged-from', RULE_B]])
def test_add_rule_rejects_invalid_predecessors(world, extra):
    path = authoring_world(world)
    before = path.read_bytes()
    result = invoke(world, 'add-rule', 'core', '--start-line', '3', '--end-line', '3', '--title', 'First', *extra)
    assert result.returncode != 0
    assert path.read_bytes() == before
    assert not list((world.root / 'instructions/rules').glob('*.json'))


def test_refresh_unique_quote_only(world):
    module = load_assembler(world)
    old = clause_record(module)
    changed = b'- Always use conventional commits.\n'
    updated = module.refresh_rule(old, changed, {})
    assert updated['revisions'][0] == old['revisions'][0]
    assert len(updated['revisions']) == 2
    assert updated['revisions'][-1]['clauses'][0]['offset'] == 13
    assert updated['assessments'] == old['assessments']
    assert module.refresh_rule(updated, changed, {}) == updated
    for data, count in [(b'- Different intent.\n', 0), (b'- conventional commits conventional commits\n', 2)]:
        with pytest.raises(ValueError, match=f'{count} matches'):
            module.refresh_rule(old, data, {})
    assert len(old['revisions']) == 1


def test_refresh_explicit_selector(world):
    module = load_assembler(world)
    old = clause_record(module)
    cid = old['revisions'][0]['clauses'][0]['id']
    changed = b'- Use clear commits.\n'
    updated = module.refresh_rule(old, changed, {cid: {'text': 'clear commits', 'offset': 6}})
    assert updated['revisions'][-1]['clauses'][0]['text'] == 'clear commits'
    assert updated['revisions'][0] == old['revisions'][0]
    retired = module.refresh_rule(old, changed, {cid: {'retire': True}})
    assert retired['revisions'][-1]['clauses'] == []
    with pytest.raises(ValueError): module.refresh_rule(old, changed, {cid: {'text': 'clear', 'offset': 0}})
    with pytest.raises(ValueError): module.refresh_rule(old, changed, {CLAUSE_A: {'retire': False}})


@pytest.mark.parametrize('explicit_selector', [False, True])
def test_targeted_refresh_leaves_other_stale_rules_untouched(world, explicit_selector):
    module = load_assembler(world)
    paths, scans = module.local_scans(world.root)
    rid = scans['core']['rules'][0]['id']
    old = clause_record(module); old['id'] = rid
    record_path = world.root / module.record_path(rid)
    record_path.write_bytes(module.manifest_bytes(old))
    changed = b'- Use clear commits.\n' if explicit_selector else b'- Always use conventional commits.\n'
    source = world.root / paths['core']
    source.write_bytes(marked(rid, changed))
    other = world.root / paths['git']
    other.write_bytes(other.read_bytes().replace(b'conventional', b'clear'))
    before = {p: p.read_bytes() for p in (world.root / 'instructions/rules').glob('*.json')}
    args = ['refresh', rid]
    if explicit_selector:
        selectors = world.root / 'selectors.json'
        selectors.write_text(json.dumps({CLAUSE_A: {'text': 'clear commits', 'offset': 6}}))
        args += ['--selectors', str(selectors)]
    result = invoke(world, *args)
    assert result.returncode == 0, result.stderr
    assert [p for p, data in before.items() if p.read_bytes() != data] == [record_path]
    updated = module.read_rule_set(world.root)[rid]
    assert updated['revisions'][:-1] == old['revisions']
    assert updated['revisions'][-1]['text'] == changed.decode()
    assert source.read_bytes() == marked(rid, changed)
    result = build(world, 'check')
    assert result.returncode == 1 and b'stale rule record' in result.stderr and b'git.md' in result.stderr


def test_add_rule_leaves_other_stale_rules_untouched(world):
    module = load_assembler(world)
    source = world.root / 'instructions/fragments/core.md'
    source.write_bytes(source.read_bytes().replace(b'Composition', b'Compose'))
    line = len(source.read_bytes().splitlines()) + 1
    source.write_bytes(source.read_bytes() + b'- New obligation.\n')
    before = {p: p.read_bytes() for p in (world.root / 'instructions/rules').glob('*.json')}
    result = invoke(world, 'add-rule', 'core', '--start-line', str(line), '--end-line', str(line), '--title', 'New')
    assert result.returncode == 0, result.stderr
    rid = re.search(rb'rule:[0-9a-f]{32}', result.stdout)[0].decode()
    assert module.read_rule_set(world.root)[rid]['revisions'][0]['text'] == '- New obligation.\n'
    assert all(p.read_bytes() == data for p, data in before.items())
    result = build(world, 'check')
    assert result.returncode == 1 and b'stale rule record' in result.stderr and b'core.md' in result.stderr


def test_authoring_stale_rule_still_rejects_dangling_relations(world):
    module = load_assembler(world)
    record = module.new_rule_record(RULE_A, 'Intent', b'- Old intent.\n')
    record['relations'] = [{'kind': 'split_from', 'targets': [RULE_B]}]
    scan = module.scan_rules(marked(RULE_A, b'- New intent.\n'))
    with pytest.raises(ValueError, match='dangling rule relation'):
        module.check_authoring_set({RULE_A: record}, {'core': scan})


def test_add_rule_staged_source_and_symlink(world):
    path = authoring_world(world)
    module = load_assembler(world)
    git(world.root, 'add', str(path))
    with pytest.raises(ValueError, match='unstage.*keeping.*refresh.*restage'):
        module.add_rule(world.root, add_args(module))
    git(world.root, 'reset', '--', str(path))
    target = world.root / 'safe-copy.md'
    path.rename(target)
    path.symlink_to(target)
    with pytest.raises(ValueError, match='symlink'): module.add_rule(world.root, add_args(module))


@pytest.mark.parametrize('fail_at', [1, 2, 3])
def test_add_rule_partial_creation_resume(world, monkeypatch, capsys, fail_at):
    path = authoring_world(world)
    module = load_assembler(world)
    original, replacements = module.os.replace, []
    def interrupt(src, dst):
        replacements.append(str(dst))
        if len(replacements) == fail_at: raise OSError('injected interruption')
        return original(src, dst)
    monkeypatch.setattr(module.os, 'replace', interrupt)
    with pytest.raises((ValueError, OSError), match='interruption'):
        module.add_rule(world.root, add_args(module))
    output = capsys.readouterr()
    rid = re.search(r'rule:[0-9a-f]{32}', output.out + output.err)[0]
    monkeypatch.setattr(module.os, 'replace', original)
    if fail_at > 1:
        with pytest.raises(ValueError): module.add_rule(world.root, add_args(module, resume=rid, title='Changed'))
    module.add_rule(world.root, add_args(module, resume=rid))
    assert [r['id'] for r in module.scan_rules(path.read_bytes())['rules']] == [rid]
    assert list(module.read_rule_set(world.root)) == [rid]
    assert not list((world.root / 'instructions/rules/pending').glob('*.json'))


def test_refresh_partial_and_missing_history(world, monkeypatch):
    path = authoring_world(world)
    module = load_assembler(world)
    module.add_rule(world.root, add_args(module, 5, title='Second'))
    module.add_rule(world.root, add_args(module))
    records = module.read_rule_set(world.root)
    git(world.root, 'add', '.')
    git(world.root, 'commit', '-qm', 'test: retain records')
    path.write_bytes(path.read_bytes().replace(b'intent.', b'new intent.'))
    args = module.build_parser().parse_args(['refresh'])
    replace = module.os.replace
    written = []
    def interrupt(src, dst):
        if written: raise OSError('injected interruption')
        replace(src, dst); written.append(dst)
    monkeypatch.setattr(module.os, 'replace', interrupt)
    with pytest.raises(ValueError, match='written.*unwritten'): module.refresh(world.root, args)
    monkeypatch.setattr(module.os, 'replace', replace)
    module.refresh(world.root, args)
    assert all(len(r['revisions']) == 2 for r in module.read_rule_set(world.root).values())
    module.refresh(world.root, args)
    assert all(len(r['revisions']) == 2 for r in module.read_rule_set(world.root).values())
    missing = world.root / 'instructions/rules' / (next(iter(records))[5:] + '.json')
    missing.unlink()
    with pytest.raises(ValueError, match='corruption.*restore'): module.refresh(world.root, args)


def test_refresh_batch_prevalidation_and_staged_record(world):
    path = authoring_world(world)
    module = load_assembler(world)
    old = clause_record(module)
    second = module.new_rule_record(RULE_B, 'Second', b'- Second intent.\n')
    directory = world.root / 'instructions/rules'
    directory.mkdir()
    for record in [old, second]: (directory / (record['id'][5:] + '.json')).write_bytes(module.manifest_bytes(record))
    path.write_bytes(b'## Rules\n\n' + marked(old['id'], b'- No matching quote.\n') + b'\n' + marked(RULE_B, b'- Second new intent.\n'))
    before = {p: p.read_bytes() for p in directory.glob('*.json')}
    args = module.build_parser().parse_args(['refresh'])
    with pytest.raises(ValueError, match='0 matches'): module.refresh(world.root, args)
    assert {p: p.read_bytes() for p in before} == before
    path.write_bytes(path.read_bytes().replace(b'No matching quote.', b'Use conventional commits.'))
    git(world.root, 'add', 'instructions/rules')
    with pytest.raises(ValueError, match='unstage'): module.refresh(world.root, args)


def test_refresh_selector_file_survives_partial_retry(world, monkeypatch):
    path = authoring_world(world)
    module = load_assembler(world)
    a = clause_record(module)
    b = json.loads(json.dumps(a)); b['id'] = RULE_B; b['revisions'][0]['clauses'][0]['id'] = 'clause:' + 'd' * 32
    directory = world.root / 'instructions/rules'; directory.mkdir()
    for record in (a, b): (directory / (record['id'][5:] + '.json')).write_bytes(module.manifest_bytes(record))
    path.write_bytes(b'## Rules\n\n' + marked(a['id'], b'- Use clear commits.\n') + b'\n' + marked(b['id'], b'- Use clear commits.\n'))
    selectors = world.root / 'selectors.json'
    selectors.write_text(json.dumps({r['revisions'][0]['clauses'][0]['id']: {'text': 'clear commits', 'offset': 6} for r in (a, b)}))
    args = module.build_parser().parse_args(['refresh', '--selectors', str(selectors)])
    replace = module.os.replace; completed = []
    def interrupt(src, dst):
        if completed: raise OSError('injected interruption')
        replace(src, dst); completed.append(dst)
    monkeypatch.setattr(module.os, 'replace', interrupt)
    with pytest.raises(ValueError): module.refresh(world.root, args)
    monkeypatch.setattr(module.os, 'replace', replace)
    module.refresh(world.root, args)
    assert all(len(r['revisions']) == 2 for r in module.read_rule_set(world.root).values())
    module.refresh(world.root, args)


def test_add_rule_refuses_record_directory_symlink(world):
    authoring_world(world)
    module = load_assembler(world)
    directory = world.root / 'elsewhere'; directory.mkdir()
    (world.root / 'instructions/rules').symlink_to(directory, target_is_directory=True)
    with pytest.raises(ValueError, match='symlink'): module.add_rule(world.root, add_args(module))
    assert not list(directory.iterdir())


def test_git_pilot_claim_boundaries(world):
    module = load_assembler(world)
    r = clause_record(module)
    pilot = json.loads((ROOT / 'tests/fixtures/rule-provenance/historical-excerpt.json').read_bytes())
    r['events'], r['sources'] = pilot['events'], pilot['sources']
    event = r['events'][0]
    event['subject']['id'] = r['revisions'][0]['clauses'][0]['id']
    module.validate_rule(r)  # Historical clause origins do not require whole old prose.
    assert event['occurred_at'] is None and event['claim']['authorship']['actor'] == 'unknown'
    _, scans, ctx = judgment_world(module)
    event['claim']['adoption'] = dict(status='authorized-scope', actor='human', target=dict(binding='scope', reference='task:fixture', revision=None, scope='Named work only.'), evidence=['source-1'], covers_clauses=False)
    assert 'unknown-origin' in finding_kinds(module.assess_rules({r['id']: r}, [ctx], scans))
    a = assessment(r, ctx); a['subject'] = event['subject']; r['assessments'] = [a]
    with pytest.raises(ValueError): module.validate_rule(r)
    r['assessments'] = []
    event['claim']['adoption']['status'] = 'accepted'
    event['claim']['adoption']['target'] = dict(binding='revision', id=r['id'], sha256=r['revisions'][0]['sha256'])
    with pytest.raises(ValueError, match='historical'): module.validate_rule(r)


def test_git_pilot_unknown_commit_locator(world):
    module = load_assembler(world)
    r = module.new_rule_record(RULE_A, 'Uncommitted', b'- Keep this.\n')
    r['revisions'][0]['locator'] = dict(kind='git', owner='lore', path='instructions/fragments/core.md', revision=None, reference='Uncommitted text, identified by subject hash.')
    module.validate_rule(r)
    r['revisions'][0]['locator']['revision'] = 'HEAD'
    with pytest.raises(ValueError): module.validate_rule(r)


def test_git_pilot_authoring_workflow(world):
    commit_pair(world)
    module = load_assembler(world)
    source = world.root / 'instructions/fragments/core.md'
    source.write_bytes(source.read_bytes() + b'- New standing preference.\n')
    rejected = build(world, 'check')
    assert b'add-rule' in rejected.stderr and b'exclusion' in rejected.stderr
    line = len(source.read_bytes().splitlines())
    result = invoke(world, 'add-rule', 'core', '--start-line', str(line), '--end-line', str(line), '--title', 'New preference')
    assert result.returncode == 0, result.stderr
    rid = re.search(rb'rule:[0-9a-f]{32}', result.stdout)[0].decode()
    path = world.root / module.record_path(rid); r = json.loads(path.read_bytes())
    r['impact'] = dict(tier='low', categories=['style'], reason='Fixture standing style preference.')
    adopted = json.loads((ROOT / 'tests/fixtures/rule-provenance/reaffirmed.json').read_bytes())
    r['sources'], r['events'] = adopted['sources'], adopted['events']
    subject = dict(binding='revision', id=rid, sha256=r['revisions'][0]['sha256'])
    r['events'][0]['subject'] = subject; r['events'][0]['claim']['adoption']['target'] = subject
    path.write_bytes(module.manifest_bytes(r))
    assert build(world).returncode == 0
    before = outputs(world)
    r['purpose'] = dict(text='Paraphrase: keep a fixture preference.', basis='inferred', sources=['source-1'])
    path.write_bytes(module.manifest_bytes(r))
    assert build(world, 'check').returncode == 0 and outputs(world) == before
    commit_pair(world)
    source.write_bytes(source.read_bytes().replace(b'New standing preference', b'Edited standing preference'))
    git(world.root, 'add', str(source))
    stale = build(world, 'check')
    assert stale.returncode == 1 and b'unstage' in stale.stderr and b'keeping' in stale.stderr
    assert invoke(world, 'refresh').returncode == 1
    git(world.root, 'reset', '--', str(source))
    assert invoke(world, 'refresh').returncode == 0
    assert build(world).returncode == 0
    git(world.root, 'add', '.')
    assert build(world, 'check').returncode == 0
    _, _, ctx = judgment_world(module)
    ctx['instructions'] = [dict(ref=rid, owner='lore', sha256=json.loads(path.read_bytes())['revisions'][-1]['sha256'], reason=None)]
    paths=[]
    for name in ('claude', 'codex'):
        ctx['name']=name;ctx['harness']['name']=name
        target=world.root/(name+'.json');target.write_bytes(module.manifest_bytes(ctx));paths.extend(['--context',str(target)])
    result=invoke(world,'provenance','--json',*paths)
    assert result.returncode==0,result.stderr
    report=json.loads(result.stdout)
    assert {c['name'] for c in report['contexts']}=={'claude','codex'}
    assert len([f for f in report['findings'] if f['subject']==rid and f['kind']=='unknown-origin'])==2


def test_refresh_reverted_revision_preserves_its_clauses(world):
    path = authoring_world(world); module = load_assembler(world)
    record = clause_record(module); original = record['revisions'][0]['text'].encode()
    cid = record['revisions'][0]['clauses'][0]['id']
    record = module.refresh_rule(record, b'- Different policy.\n', {cid: {'retire': True}})
    directory = world.root / 'instructions/rules'; directory.mkdir()
    sidecar = directory / (record['id'][5:] + '.json'); sidecar.write_bytes(module.manifest_bytes(record))
    # Reverting to retained text revives that revision's bindings, without rewriting its history.
    path.write_bytes(marked(record['id'], original))
    assert invoke(world, 'refresh').returncode == 0
    path.write_bytes(marked(record['id'], original.replace(b'Use ', b'Always use ')))
    result = invoke(world, 'refresh')
    assert result.returncode == 0, result.stderr
    actual = json.loads(sidecar.read_bytes())
    current = next(r for r in actual['revisions'] if r['sha256'] == module.digest(original.replace(b'Use ', b'Always use ')))
    assert [c['id'] for c in current['clauses']] == [cid]
    assert all(old in actual['revisions'] for old in record['revisions'])
