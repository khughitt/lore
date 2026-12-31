"""Rule marker scanning, exclusion blocks, and JSON schema/record validation."""
import hashlib
import json
import re

import pytest

from lore.context._corpus import load

from ._world import CLAUSE_A, ROOT, RULE_A, RULE_B, git, load_assembler, marked

@pytest.mark.parametrize('content', [b'- Keep intent.\n', 'A café.\n'.encode(), b'| A | B |\n|---|---|\n| x | y |\n'])
def test_rule_scan_byte_identity_and_offsets(world, content):
    module = load_assembler(world)
    source = b'## Heading\n\n' + marked(RULE_A, content) + marked(RULE_B, b'Paragraph.\n')
    scan = module.scan_rules(source)
    assert scan['rendered'] == b'## Heading\n\n' + content + b'Paragraph.\n'
    assert scan['rules'][0] == {'id': RULE_A, 'text': content.decode(), 'sha256': hashlib.sha256(content).hexdigest(),
                                'offset': 12, 'length': len(content)}
    reverse = module.scan_rules(marked(RULE_B, b'Paragraph.\n') + marked(RULE_A, content))
    assert reverse['rules'][1]['sha256'] == scan['rules'][0]['sha256']
    assert scan['uncovered'] == []


@pytest.mark.parametrize('source', [
    marked(RULE_A, b'x\n') + marked(RULE_A, b'y\n'),
    marked(RULE_A, marked(RULE_B, b'x\n')),
    marked(RULE_A, b'x\n').replace((RULE_A + ' end').encode(), (RULE_B + ' end').encode()),
    b'<!-- rule:broken begin -->\nx\n',
    b'```md\n' + marked(RULE_A, b'x\n') + b'```\n',
    marked(RULE_A, b'x\n')[:-1], marked(RULE_A, b'x\n') + b'\n',
    b'\xff\n', marked(RULE_A, b'x\n\n'),
])
def test_rule_marker_errors(world, source):
    with pytest.raises((ValueError, UnicodeError)):
        load_assembler(world).scan_rules(source)


def test_exclusion_block_boundaries(world):
    module = load_assembler(world)
    scan = module.scan_rules(b'## Heading\n\nIntro.\n\n```md\n\n# code\n```\n' + marked(RULE_A, b'- Rule.\n'))
    assert scan['uncovered'] == [dict(text='Intro.\n', start_line=3, end_line=3),
                                  dict(text='```md\n\n# code\n```\n', start_line=5, end_line=8)]
    record = module.new_rule_record(RULE_A, 'Rule', b'- Rule.\n')
    with pytest.raises(ValueError, match='add-rule.*exclusion'):
        module.validate_rule_set({RULE_A: record}, {'core': scan}, {})
    exclusions = {'core': [dict(text=b['text'], reason='example/connective prose') for b in scan['uncovered']]}
    module.validate_rule_set({RULE_A: record}, {'core': scan}, exclusions)
    exclusions['core'].append(dict(text='unused\n', reason='invalid'))
    with pytest.raises(ValueError, match='exclusion'):
        module.validate_rule_set({RULE_A: record}, {'core': scan}, exclusions)


def test_record_schema_and_bindings(world):
    module = load_assembler(world)
    record = module.new_rule_record(RULE_A, 'Keep intent', b'- Keep intent.\n')
    module.validate_rule(record)
    assert record['impact']['tier'] == 'unknown'
    assert record['events'] == record['assessments'] == []
    scan = module.scan_rules(marked(RULE_A, b'- Keep intent.\n'))
    module.validate_rule_set({RULE_A: record}, {'core': scan}, {})
    for change in ('extra', 'hash', 'missing', 'retired', 'dangling'):
        bad = json.loads(json.dumps(record))
        if change == 'extra': bad['extra'] = 1
        if change == 'hash': bad['revisions'][0]['sha256'] = '0' * 64
        if change == 'retired': bad['state'] = 'retired'
        if change == 'dangling': bad['relations'] = [{'kind': 'split_from', 'targets': [RULE_B]}]
        with pytest.raises(ValueError):
            module.validate_rule_set({} if change == 'missing' else {RULE_A: bad}, {'core': scan}, {})


def test_record_schema_clause_quote_and_retired_history(world):
    module = load_assembler(world)
    r = module.new_rule_record(RULE_A, 'Intent', b'- Keep intent.\n')
    rev = r['revisions'][0]
    clause = dict(id=CLAUSE_A, text='Keep intent.', offset=2, sha256=hashlib.sha256(b'Keep intent.').hexdigest(),
                  parent_sha256=rev['sha256'], overlaps=[])
    rev['clauses'].append(clause)
    module.validate_rule(r)
    clause['offset'] = 3
    with pytest.raises(ValueError, match='clause'):
        module.validate_rule(r)
    clause['offset'] = 2
    r['state'] = 'retired'
    module.validate_rule_set({RULE_A: r}, {}, {})


def test_record_schema_fixtures(world):
    module = load_assembler(world)
    fixtures = ROOT / 'tests/fixtures/rule-provenance'
    for name in ('simple', 'compound', 'historical-excerpt', 'reaffirmed'):
        module.validate_rule(json.loads((fixtures / (name + '.json')).read_text()))
    bad = json.loads((fixtures / 'invalid.json').read_text())
    with pytest.raises(ValueError): module.validate_rule(bad)
    for name, schema in module.rule_schemas().items():
        assert json.loads((ROOT / f'instructions/schemas/{name}.json').read_text()) == schema


def test_rule_reader_uses_selected_index(world):
    module = load_assembler(world)
    r = module.new_rule_record(RULE_A, 'Intent', b'- Keep intent.\n')
    path = world.root / 'instructions/rules' / (RULE_A[5:] + '.json')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(r))
    git(world.root, 'add', 'instructions/rules')
    path.write_text('invalid')
    assert module.read_rule_set(world.root, index=True)[RULE_A] == r
    with pytest.raises(ValueError): module.read_rule_set(world.root)


def test_record_schema_historical_and_duplicate_events(world):
    module = load_assembler(world)
    path = ROOT / 'tests/fixtures/rule-provenance/historical-excerpt.json'
    record = json.loads(path.read_bytes())
    module.validate_rule(record)
    record['events'].append(record['events'][0])
    with pytest.raises(ValueError, match='duplicate events'):
        module.validate_rule(record)
    record['events'].pop()
    record['assessments'] = [{'id': 'a1', 'kind': 'applicability', 'subject': record['events'][0]['subject']}]
    with pytest.raises(ValueError):
        module.validate_rule(record)


def test_window_route():
    """Each home delivers one handover. Only the loop acts after confirmation."""
    corpus = load(ROOT, view='working')
    rules = [corpus.artifact[r.offset:r.offset + r.length].decode() for r in corpus.rules]
    routes = [text for text in rules if 'quiet-window check' in text]
    assert len(routes) == 1
    route = routes[0]
    assert len(route.split()) <= 90
    homes = ROOT / 'instructions/homes'
    assert (homes / 'claude.md').read_text().count(route) == 1
    agy = (homes / 'agy/rules/01-decisions.md').read_text()
    assert 'trigger: always_on' in agy and agy.count(route) == 1

    steps = ' '.join(route.split())
    assert re.findall(r'`quiet-window ([^`]+)`', steps) == [
        'check <task>', 'open --until HH:MM', 'status', 'report',
    ]
    preparation, operation = steps.split('`quiet-window status`')
    assert 'quiet-job.v1' in preparation and 'operator' in preparation
    assert 'loop' in operation and 'grant' in operation and 'without questions' in operation
    assert 'host-budget-leases.md' in steps

    service, = [' '.join(text.split()) for text in rules if 'systemd-run --user' in text]
    assert 'Opening a quiet window approves its loop and grant-covered launches' in service
    assert 'services lasting over two hours' in service
    assert "Otherwise a process outliving the session needs the user's approval at that moment" in service
    capacity, = [' '.join(text.split()) for text in rules if 'host-budget mode night' in text]
    assert 'Use a quiet window for unattended work' in capacity
    assert 'For attended work, once the user confirms availability' in capacity

    guide = (ROOT / 'skills/references/host-budget-leases.md').read_text()
    unattended, attended = guide.split('## Attended work')
    assert 'host-budget lease' in attended
    advice = ' '.join(unattended.split()).lower()
    for passage in (steps, service, capacity, advice):
        assert not re.search(
            r'\b(sudo|ask|prompt|consult|host-timers)\b|(second|another) (timer )?hold|host-budget lease',
            passage, re.IGNORECASE,
        )
    assert 'user timers' in advice and 'system timers' in advice and 'gap' in advice
    assert 'holds to the loop' in advice and 'only `host-launch`' in advice
    assert all(answer in advice for answer in ('`covered`', '`needs-decision`', '`forbidden`'))
    assert 'disturbance evidence' in advice and 'void' in advice
    assert 'undisturbed failure stands' in advice
    assert 'deferred' in advice and 'refusals' in advice and 'quiet-window report' in advice
    assert 'quiet-window close' in advice


def test_research_pickup_route():
    """Every home sends research work to one pickup procedure, whether or not a flow runs."""
    corpus = load(ROOT, view='working')
    rules = [corpus.artifact[r.offset:r.offset + r.length].decode() for r in corpus.rules]
    route, = [text for text in rules if 'research-pickup.md' in text]
    assert len(route.split()) <= 130
    homes = ROOT / 'instructions/homes'
    assert (homes / 'claude.md').read_text().count(route) == 1
    agy = (homes / 'agy/rules/01-decisions.md').read_text()
    assert 'trigger: always_on' in agy and agy.count(route) == 1

    steps = ' '.join(route.split()).lower()
    # The trigger has to name rule-setting: a cutoff is empirical before any table is opened.
    assert 'cutoff' in steps and 'before' in steps and 'even when' in steps
    assert 'with or without a flow' in steps and 'brief' in steps and 'resum' in steps
    assert 'grants no permission' in steps
    assert 'scientific question' in steps and 'research question' not in steps


def test_open_data_rule():
    """Every home carries the data tiers, search-checklist trigger and author-contact ban inline."""
    corpus = load(ROOT, view='working')
    rule, = [r for r in corpus.rules
             if b'never contact authors' in corpus.artifact[r.offset:r.offset + r.length]]
    delivered = corpus.artifact[rule.offset:rule.offset + rule.length].decode()
    assert len(delivered.split()) <= 250
    assert (ROOT / 'instructions/AGENTS.md').read_text().count(delivered) == 1
    homes = ROOT / 'instructions/homes'
    assert (homes / 'claude.md').read_text().count(delivered) == 1
    agy = (homes / 'agy/rules/01-decisions.md').read_text()
    assert 'trigger: always_on' in agy and agy.count(delivered) == 1
    assert rule.id.removeprefix('rule:') not in (ROOT / 'instructions/applicability.toml').read_text()

    text = ' '.join(delivered.split())
    # The scope comes first: homes without selection apply the rule from its own words.
    assert text.startswith('- In research that uses or maps published data or literature')
    open_tier, gated, never, anyone = (text.index(t) for t in (
        'Public and open data comes first', 'Public but gated data',
        'Data that a paper or record describes but that was never shared publicly',
        'A source anyone can obtain'))
    assert open_tier < gated < never < anyone
    assert 'is supported' in text[gated:never] and "user's approval" in text[gated:never]
    assert 'on request from its authors' in text[never:anyone]
    assert 'permanently blocked, not pending' in text[never:anyone]
    # Single pickup route stays in Research visits; Open data triggers its checklist by name.
    assert 'research-pickup.md' not in text
    assert 'research pickup search checklist' in text
    assert '"not found in the sources read"' in text and 'name the gaps' in text
    assert 'reserve permanently blocked for never-shared data' in text
    assert 'not a missing field, cohort or dependent work' in text
    # Applying to a repository and talking to collaborators stay allowed; nothing else is exempt.
    assert 'In all cases, never contact authors or depositors for data, metadata or clarification, or propose to.' in text
    assert "applications and talking to a project's own collaborators are not author contact" in text


def test_research_pickup_procedure():
    guide = (ROOT / 'skills/references/research-pickup.md').read_text()
    flat = ' '.join(guide.split())
    # A continuing study is ruled out before either default, and the visit is reread once stamped.
    order = ['~/.agents/bin/research-stage <task-id>', 'Continuing work', 'project-default',
             '--stamp', 'Run the lookup again', '## Follow the visit', '## Brief']
    positions = [guide.index(step) for step in order]
    assert positions == sorted(positions)

    notes = re.findall(r'"research stage: ([^"]*)"', guide)
    assert notes and all(re.fullmatch(r'(Sketch|Explore|Probe|Confirm|none) — \S.*', n) for n in notes)
    assert guide.count('tasks note <task-id> "research stage:') == guide.count('" --stamp')
    assert 'Never stamp `undeclared`' in flat

    stages = dict(re.findall(r'^### (Sketch|Explore|Probe|Confirm|none)\n(.*?)(?=^##)', guide, re.M | re.S))
    assert list(stages) == ['Sketch', 'Explore', 'Probe', 'Confirm', 'none']
    for stage in ('Probe', 'Confirm'):
        assert 'Explore basis' in stages[stage] and 'approv' in stages[stage]
    for stage in ('Sketch', 'Explore'):
        assert 'Explore basis' not in stages[stage]
    assert 'no freeze' in ' '.join(stages['Explore'].split())
    assert 'read list' in stages['Explore']

    # Every stage that takes files gets the one download route, and only for approved files.
    every_stage = ' '.join(guide[guide.index('## Follow the visit'):guide.index('### Sketch')].split())
    assert ('Download approved data files by following `skills/research-handoffs/downloads.md` '
            'under the Science root, not with a script of your own.') in every_stage


def test_research_pickup_choice():
    """Which visit an unrecorded task gets, in the order the procedure applies."""
    guide = (ROOT / 'skills/references/research-pickup.md').read_text()
    choose = guide[guide.index('## Choose the visit'):guide.index('Record the choice once')]
    steps = {name: ' '.join(text.split()) for name, text in
             re.findall(r'^\d\. \*\*(.+?)\.\*\*(.*?)(?=^\d\. |\Z)', choose, re.M | re.S)}
    # Tooling and maps under a study's goal are not that study, so they are settled first.
    assert list(steps) == ['Tooling alone', 'A map without measured values', 'Continuing work',
                           'A declared stage that covers this work', 'Any other empirical work']
    # A new pilot under an established program is not a continuing study.
    assert 'the same study' in steps['Continuing work']
    assert 'new pilot in an established program is not continuing' in steps['Continuing work']
    # Neither an ancestor's stage nor a default is taken without checking coverage.
    declared = steps['A declared stage that covers this work']
    assert '`ancestor`' in declared and '`project-default`' in declared
    assert '`none` and Sketch never cover empirical work' in declared
    assert 'Without the [Explore basis]' in declared
    assert steps['Any other empirical work'].startswith('Explore')
    # Real data opened by a tool trial is still a look, for the worker and the reviewer.
    review = ' '.join(guide[guide.index('## Brief'):].split())
    for text in (steps['Tooling alone'], review[review.index('For `none`'):]):
        assert 'real scientific data' in text and 'reserv' in text and 'log' in text


def test_research_pickup_missing_data_checklist():
    """Calling public information missing requires accounting for all nine source categories."""
    guide = (ROOT / 'skills/references/research-pickup.md').read_text()
    section = guide[
        guide.index('## Search checklist before calling data missing'):
        guide.index('## Brief or review the work')
    ]
    categories = re.findall(r'^\d\. \*\*([^:*]+):\*\*', section, re.M)
    assert categories == [
        'Article',
        'Publisher supplements',
        'Repository record and repository supplements',
        'Raw and processed files',
        'Code and packages named by the paper',
        'Other deposits of the same samples',
        'Related papers',
        'Curated copies',
        'Local holdings',
    ]

    flat = ' '.join(section.split())
    assert 'compact list or table suffices' in flat
    assert 'enumerated separately from publisher supplements' in flat
    assert 'items **listed** (enumerated) from contents **actually searched**' in flat
    assert all(word in flat for word in ('sheets', 'fields', 'headers'))
    assert 'what does not apply and why' in flat and 'what remains unchecked and why' in flat

    reporting = section[section.index('### Reporting rules and examples'):]
    bullets = dict(re.findall(r'^- \*\*([^:*]+):\*\*(.*?)(?=^- \*\*|\Z)', reporting, re.M | re.S))
    assert list(bullets) == [
        'Incomplete search or limited access',
        'Complete search',
        'Fetch failure and gated sources',
    ]

    incomplete = ' '.join(bullets['Incomplete search or limited access'].split())
    assert '"not found in the sources read"' in incomplete
    assert 'name the unchecked gaps in the first report' in incomplete
    assert 'Reuse permitted listings' in incomplete
    assert 'Stop at the existing read boundary' in incomplete
    assert 'grants no access' in incomplete and 'requires no extra read' in incomplete
    assert 'Table S1 (sheet 1 of 2' in incomplete and 'Table S1 sheet 2' in incomplete
    assert 'Table S2' in incomplete and 'Appendix S1' in incomplete

    complete = ' '.join(bullets['Complete search'].split())
    assert 'state what the missing field prevents' in complete or 'stating what the missing field prevents' in complete
    assert 'cannot establish that a dataset was never shared or disqualify an entire cohort' in complete
    assert 'Reserve `"permanently blocked"` for data established as never publicly shared' in complete
    assert 'never for a missing field, cohort or dependent work' in complete
    assert 'not "permanently blocked"' in complete

    fetch = ' '.join(bullets['Fetch failure and gated sources'].split())
    assert 'ask the user for a copy and keep that file private' in fetch
    assert 'Public but gated repositories' in fetch and 'separate access-request task' in fetch
    assert 'Never contact authors or depositors' in fetch and 'propose doing so' in fetch

    review = ' '.join(guide[guide.index('## Brief or review the work'):].split())
    assert 'search checklist' in review and '"permanently blocked"' in review


def delivered_rule(identity):
    """One rule's whitespace-normalised text, checked to reach the Claude and agy homes whole."""
    corpus = load(ROOT, view='working')
    rule, = [r for r in corpus.rules if r.id == identity]
    text = corpus.artifact[rule.offset:rule.offset + rule.length].decode()
    homes = ROOT / 'instructions/homes'
    assert (homes / 'claude.md').read_text().count(text) == 1
    assert (homes / 'agy/rules/14-reviews.md').read_text().count(text) == 1
    return ' '.join(text.split())


def test_closed_effort_trial_rule():
    """Only a task that already holds an assignment looks one up, and only for a native child."""
    effort = delivered_rule('rule:00bc708d91bf4a1b80ce498d206479e4')
    assert len(effort.split()) <= 150
    assert 'draws no new assignments' in effort
    assert 'without an `effort: reviewer-effort-1` note needs no lookup' in effort
    assert 'headless review process of any harness' in effort
    assert 'before dispatching an independent native model review' in effort
    assert '`effort` on a non-fork child' in effort
    assert 'If the level cannot be set, resolve that before launching' in effort
    assert 'never read as a level' in effort
    briefs = delivered_rule('rule:6e47fe41e61e4fa4a39e084d05e7a8a1')
    assert "different model from the author's" in briefs and 'authorizes no launch' in briefs
    assert 'where one is available and its launch is authorized' in briefs
    pair = delivered_rule('rule:f261417fd1e34bf596f041a7437bf023')
    artifact = ' '.join((ROOT / 'instructions/AGENTS.md').read_text().split())
    for gone in ('effort draw', 'reviewer-effort arms', 'draws no reviewer', 'review-effort compute',
                 'observed identity/effort'):
        assert gone not in artifact
    assert "paired reviewer's rounds are ordinary review rounds." in pair


def test_reviewer_identity_rule():
    """Who records a round, where a session id comes from, and what a reviewer never prints."""
    recording = delivered_rule('rule:96745a06cd69497b8ffe0511c66bda2f')
    fallback = delivered_rule('rule:c7937306f4db45d889f8b03b97b7424a')
    assert 'Agent-tool subagent' in recording and 'Agent-tool subagent' in fallback
    assert 'subagent does not run the command' in fallback
    assert 'subagent gives no session, in this or any other review' in fallback
    assert 'or, outside a subagent, `CLAUDE_CODE_SESSION_ID`' in fallback
    assert '--fallback-for claude-code:<agentId>' in fallback
    assert '`claude -p`' in fallback
    for variable in ('CODEX_THREAD_ID', 'ANTIGRAVITY_CONVERSATION_ID', 'PI_SESSION_ID',
                     'CLAUDE_CODE_SESSION_ID'):
        assert variable in fallback
    never = fallback[fallback.index('never prints the environment'):]
    for route in ('`env`', '`printenv`', '`set`', '`export`', '`declare`', '`/proc/*/environ`'):
        assert route in never
    assert 'for any purpose' in never and 'filtered or redacted' in never
    assert 'without a variable name, whatever the options' in never
    # A review with no task has no JSON route: the command and the schema both need a task.
    assert 'its request named no task' not in fallback
    assert 'no round is recorded' in fallback
    saved = delivered_rule('rule:046dfb8c365f454a86390b6b4167e487')
    assert 'Agent-tool subagent' in saved
    assert 'verified reviewer identity' not in saved
    critic = ' '.join((ROOT / 'skills/curate-code/SKILL.md').read_text().split())
    assert 'verified reviewer identity' not in critic


def test_review_document_reaches_its_task():
    saved = delivered_rule('rule:046dfb8c365f454a86390b6b4167e487')
    # Asked directly or dispatched, a review that names a task ends on that task.
    assert 'a review whose request names a task is saved on that task' in saved
    assert 'asked by a person or dispatched by a controller' in saved
    assert 'Agent-tool subagent returns its file for the controller to save' in saved
    assert 'any other file as kind `report`' in saved
    # The second route is keyed on what the command refuses, never on a list of kinds.
    attach = saved[saved.index('has no kind for what was reviewed, or refuses to bind it'):]
    assert attach.index('tasks attach') < attach.index('names no task')
    for part in ('--name <slug>-report.md', '--caption', '--note', '--stamp'):
        assert part in attach
    assert 'naming its reviewer and the reviewed revision' in attach
    assert 'outside the reviewed code and inputs' in attach[:attach.index('tasks attach')]
    assert 'does not begin with `review:`' in attach
    assert 'If the attach fails' in attach and 'the recipient attaches it' in attach
    # A prescribed dated document replaces both routes and is linked, never copied.
    assert 'where a skill prescribes one' in attach
    assert 'linked on its task with `tasks edit <id> --ref` and not attached' in attach
    rounds = delivered_rule('rule:96745a06cd69497b8ffe0511c66bda2f')
    assert 'other file deliverable (kind `report`)' in rounds
    assert '`report review:`' in rounds
    assert 'record a review of any other artifact' not in delivered_rule(
        'rule:f8ca50a059d941f2a8ee677a59d71f7c')


def test_agy_opens_the_review_rules_when_they_apply():
    text = (ROOT / 'instructions/homes/agy/rules/14-reviews.md').read_text()
    description = text.split('description: ', 1)[1].split('\n', 1)[0]
    assert 'a review of any artifact' in description
    assert 'before filing, starting or closing a task' in description
    assert 'fell short or a behaviour that recurred' in description


def test_recurring_behaviour_fix_rule():
    rule = delivered_rule('rule:ec43a27bb01f433c987c440ffd2e82cc')
    assert 'the user says it repeats, or an earlier fix for it closed as `done`' in rule
    assert 'before the fix lands, what is counted' in rule
    assert 'the level it must fall to and how long it must stay there' in rule
    assert 'may close once it is live' in rule
    assert 'same priority' in rule and 'never shelved' in rule
    assert 'holds the goal until that is met' in rule
    assert 'dated hand check of a stated number of later sessions' in rule
    assert 'no new metric or tool' in rule
    assert 'Ordinary bug fixes and first reports are outside' in rule
