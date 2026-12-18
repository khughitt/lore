"""A layout partitions the corpus into rule files that stay inside the harness's limits."""
import pytest

from lore.context import ContextError, check
from lore.context._cutting import keep
from lore.context._rule_files import layout_homes, parse_layout, render_rule_files, write_rule_files

from .conftest import A, AH, B, BH, C, CH, build, corpus_of, git, git_repo

LAYOUT = 'instructions/homes/agy/layout.toml'
RULES = 'instructions/homes/agy/rules'
ALWAYS = b'---\ntrigger: always_on\n---\n'
WHEN = 'Read before running tests.'
ON_DEMAND = f'---\ntrigger: model_decision\ndescription: {WHEN}\n---\n'.encode()


def example():
    return build([
        ('text', '## First\n\n'), ('rule', AH, '- a always\n'), ('rule', BH, '- b on demand\n'),
        ('text', '\n## Second\n\n'), ('rule', CH, '- c always\n'), ('text', '\n'),
        ('generated', '<!-- generated -->\n## Projects\n\n- one project\n'),
    ])


def layout(*, first='fragments = ["fragment-0"]', tests_rules=f'rules = ["{B}"]',
           tests_fragments='fragments = ["generated-1"]', file_limit=24000, always_on_limit=44000,
           description=WHEN, extra=''):
    return f'''schema = 1
file_limit = {file_limit}
always_on_limit = {always_on_limit}

[[file]]
name = "00-core"
trigger = "always_on"
{first}

[[file]]
name = "10-tests"
trigger = "model_decision"
description = {description!r}
{tests_rules}
{tests_fragments}
{extra}'''.replace("'", '"').encode()


def rendered(raw=None, parts=None):
    corpus = corpus_of(*(parts or example()))
    return render_rule_files(corpus, parse_layout(raw or layout()))


def test_each_rule_and_generated_section_lands_in_exactly_one_file_under_its_headings():
    files = rendered()
    assert files == {
        '00-core': ALWAYS + b'## First\n\n- a always\n\n## Second\n\n- c always\n',
        '10-tests': ON_DEMAND + b'## First\n\n- b on demand\n\n<!-- generated -->\n## Projects\n\n- one project\n',
    }


def test_a_rule_named_by_id_leaves_the_file_that_names_its_fragment():
    files = rendered(layout(tests_rules=f'rules = ["{B}", "{C}"]'))
    assert b'- c always' not in files['00-core'] and b'## Second' not in files['00-core']
    assert files['10-tests'].endswith(b'## First\n\n- b on demand\n\n## Second\n\n- c always\n\n<!-- generated -->\n## Projects\n\n- one project\n')


@pytest.mark.parametrize(('change', 'message'), [
    ({'first': ''}, f'{A} in fragment fragment-0 is assigned to no file'),
    ({'tests_fragments': ''}, 'generated fragment generated-1 is assigned to no file'),
    ({'first': f'fragments = ["fragment-0"]\nrules = ["{B}"]'}, f'{B} is listed in 00-core and 10-tests'),
    ({'tests_fragments': 'fragments = ["generated-1", "fragment-0"]'}, 'fragment fragment-0 is named by 00-core and 10-tests'),
    ({'tests_rules': 'rules = ["rule:' + 'd' * 32 + '"]'}, 'rule:' + 'd' * 32 + ' in 10-tests is not a rule'),
    ({'tests_fragments': 'fragments = ["generated-1", "missing"]'}, 'fragment missing in 10-tests is not a fragment'),
])
def test_incomplete_or_ambiguous_assignment_is_refused(change, message):
    with pytest.raises(ContextError, match=message):
        rendered(layout(**change))


def test_a_file_over_the_per_file_limit_is_refused_with_its_size():
    files = rendered()
    size = len(files['10-tests'])
    assert size > len(files['00-core'])
    assert rendered(layout(file_limit=size))
    with pytest.raises(ContextError, match=f'10-tests.md is {size} bytes, over the {size - 1}-byte file limit'):
        rendered(layout(file_limit=size - 1))


def test_only_always_on_files_count_toward_the_always_on_limit():
    files = rendered()
    core = len(files['00-core'])
    assert len(files['10-tests']) > 1
    assert rendered(layout(always_on_limit=core))
    with pytest.raises(ContextError, match=f'always-on files total {core} bytes, over the {core - 1}-byte limit'):
        rendered(layout(always_on_limit=core - 1))


@pytest.mark.parametrize(('raw', 'message'), [
    (layout(description=''), '10-tests needs a description'),
    (layout(description='Read before tests: all of them'), '10-tests description must be one plain line'),
    (layout(description='read before tests'), '10-tests description must be one plain line'),
    (layout(description='Read before tests #1'), '10-tests description must be one plain line'),
    (layout(description='Read before\ntests'), '10-tests description must be one plain line'),
    (layout().replace(b'trigger = "always_on"', b'trigger = "always_on"\ndescription = "Core rules."'),
     '00-core is always_on and takes no description'),
    (layout().replace(b'"model_decision"', b'"manual"'), "10-tests trigger must be always_on or model_decision"),
    (layout().replace(b'"10-tests"', b'"00-core"'), 'file 00-core is declared twice'),
    (layout().replace(b'"10-tests"', b'"../x"'), "invalid file name '../x'"),
    (layout().replace(b'schema = 1', b'schema = 2'), 'layout schema must be 1'),
    (layout(extra='unknown = true\n'), "10-tests has unknown key 'unknown'"),
    (b'schema = 1\nfile_limit = 24000\nalways_on_limit = 44000\n', 'layout declares no file'),
    (b'schema = [', 'layout is not TOML'),
    (layout(file_limit=0), 'layout file_limit must be a positive integer'),
    (layout().replace(b'always_on_limit = 44000', b'always_on_limit = "44000"'),
     'layout always_on_limit must be a positive integer'),
    (layout(tests_rules='rules = "rule:x"'), '10-tests rules must be a list of strings'),
    (layout(tests_fragments='fragments = [1]'), '10-tests fragments must be a list of strings'),
    (b'schema = 1\nfile_limit = 24000\nalways_on_limit = 44000\nfile = [1]\n', 'layout file entries must be tables'),
    (layout(description='Read before\u2028tests'), '10-tests description must be one plain line'),
    (layout(description='Read before NEL tests').replace(b' NEL ', '\u0085'.encode()),
     '10-tests description must be one plain line'),
    (layout(description='Yes'), '10-tests description must be one plain line'),
])
def test_layout_problems_are_refused(raw, message):
    with pytest.raises(ContextError, match=message):
        parse_layout(raw)


def test_a_file_that_receives_no_rule_is_refused():
    with pytest.raises(ContextError, match='00-core receives no rule or generated section'):
        rendered(layout(first='', tests_rules='', tests_fragments='fragments = ["fragment-0", "generated-1"]'))


def test_text_outside_every_rule_cannot_be_placed():
    parts = build([('text', '## First\n\nLoose sentence.\n\n'), ('rule', AH, '- a\n'), ('rule', BH, '- b\n'),
                   ('rule', CH, '- c\n')])
    with pytest.raises(ContextError, match='line 3 of the artifact is outside every rule'):
        rendered(layout(tests_fragments=''), parts)


def test_keep_reduces_the_artifact_to_named_rules_and_generated_ranges():
    corpus = corpus_of(*example())
    assert keep(corpus, {A, B, C}, corpus.generated) == corpus.artifact
    assert keep(corpus, {C}) == b'## Second\n\n- c always\n'
    assert keep(corpus, set(), corpus.generated) == b'<!-- generated -->\n## Projects\n\n- one project\n'


def test_keep_drops_a_heading_that_holds_none_of_the_kept_lines():
    corpus = corpus_of(*build([
        ('text', '## First\n\n'), ('rule', AH, '- a\n'), ('text', '\n## Empty\n\n## Listing\n\n'),
        ('generated', '- one project\n'), ('text', '\n## Last\n\n'), ('rule', CH, '- c\n'),
    ]))
    assert keep(corpus, {A}) == b'## First\n\n- a\n'
    assert keep(corpus, {C}) == b'## Last\n\n- c\n'
    assert keep(corpus, set(), corpus.generated) == b'- one project\n'


@pytest.fixture
def layout_repo(tmp_path):
    root = git_repo(tmp_path / 'repo', *example())
    (root / LAYOUT).parent.mkdir(parents=True)
    (root / LAYOUT).write_bytes(layout())
    write_rule_files(root)
    git(root, 'add', '-A')
    git(root, 'commit', '-qm', 'rule files')
    return root


def test_write_produces_what_check_accepts_and_removes_files_the_layout_dropped(layout_repo):
    root = layout_repo
    assert sorted(p.name for p in (root / RULES).iterdir()) == ['00-core.md', '10-tests.md']
    assert (root / RULES / '00-core.md').read_bytes() == rendered()['00-core']
    assert check(root)[0] == []
    (root / RULES / '10-tests.md').write_bytes(b'edited')
    assert any('10-tests.md is missing or stale' in problem for problem in check(root)[0])
    (root / RULES / '99-old.md').write_bytes(b'left behind')
    git(root, 'add', f'{RULES}/99-old.md')
    assert any('99-old.md is not in the layout' in problem for problem in check(root, 'working')[0])
    write_rule_files(root)
    assert sorted(p.name for p in (root / RULES).iterdir()) == ['00-core.md', '10-tests.md']
    assert check(root, 'working')[0] == []


def test_write_refuses_an_entry_git_does_not_track_and_writes_nothing(layout_repo):
    root = layout_repo
    (root / RULES / '10-tests.md').write_bytes(b'stale')
    (root / RULES / '99-mine.md').write_bytes(b'not generated here')
    with pytest.raises(ContextError, match='99-mine.md is not in the layout and git does not track it'):
        write_rule_files(root)
    assert (root / RULES / '99-mine.md').read_bytes() == b'not generated here'
    assert (root / RULES / '10-tests.md').read_bytes() == b'stale'


def test_write_refuses_a_symlinked_rules_directory(layout_repo, tmp_path):
    root = layout_repo
    elsewhere = tmp_path / 'elsewhere'
    elsewhere.mkdir()
    (elsewhere / 'other.md').write_bytes(b'kept')
    for path in (root / RULES).iterdir():
        path.unlink()
    (root / RULES).rmdir()
    (root / RULES).symlink_to(elsewhere)
    with pytest.raises(ContextError, match='refusing to write through symlink'):
        write_rule_files(root)
    assert sorted(p.name for p in elsewhere.iterdir()) == ['other.md']


def test_write_reports_a_rules_path_that_is_not_a_directory(layout_repo):
    root = layout_repo
    for path in (root / RULES).iterdir():
        path.unlink()
    (root / RULES).rmdir()
    (root / RULES).write_bytes(b'a file')
    with pytest.raises(ContextError, match='cannot list .*rules/: Not a directory'):
        write_rule_files(root)


def test_check_reads_the_staged_layout_and_outputs_together(layout_repo):
    root = layout_repo
    (root / LAYOUT).write_bytes(layout(description='Read before running any test.'))
    git(root, 'add', LAYOUT)
    write_rule_files(root)
    assert check(root, 'working')[0] == []
    assert any('10-tests.md is missing or stale' in problem for problem in check(root)[0])
    git(root, 'add', RULES)
    assert check(root)[0] == []
    git(root, 'rm', '-q', '--cached', f'{RULES}/00-core.md')
    assert any('00-core.md is missing or stale' in problem for problem in check(root)[0])


def test_a_staged_check_reads_the_staged_layout_not_the_working_one(layout_repo):
    root = layout_repo
    (root / LAYOUT).write_bytes(layout(description='Read before running any test.'))
    write_rule_files(root)
    git(root, 'add', LAYOUT, RULES)
    (root / LAYOUT).write_bytes(layout(description='Read before running some tests.'))
    assert check(root, 'index')[0] == []
    assert any('10-tests.md is missing or stale' in problem for problem in check(root, 'working')[0])


def test_check_reports_a_layout_the_corpus_outgrew(layout_repo):
    root = layout_repo
    (root / LAYOUT).write_bytes(layout(always_on_limit=10))
    problems = check(root)[0]
    assert any('always-on files total' in problem and 'homes/agy' in problem for problem in problems)


def test_write_refuses_a_symlinked_output(layout_repo, tmp_path):
    root = layout_repo
    target = tmp_path / 'elsewhere.md'
    target.write_bytes(b'kept')
    (root / RULES / '00-core.md').unlink()
    (root / RULES / '00-core.md').symlink_to(target)
    with pytest.raises(ContextError, match='refusing to replace symlink'):
        write_rule_files(root)
    assert target.read_bytes() == b'kept'


@pytest.mark.parametrize('staged', [False, True])
def test_outputs_without_their_layout_are_a_problem(layout_repo, staged):
    root = layout_repo
    (root / LAYOUT).unlink()
    if staged:
        git(root, 'add', LAYOUT)
    assert any(LAYOUT in problem for problem in check(root)[0])


def test_a_staged_check_lists_stray_outputs_from_the_index(layout_repo):
    root = layout_repo
    stray = root / RULES / '99-old.md'
    stray.write_bytes(b'left behind')
    git(root, 'add', f'{RULES}/99-old.md')
    stray.unlink()
    assert any('99-old.md is not in the layout' in problem for problem in check(root)[0])
    assert check(root, 'working')[0] == []


def test_listing_the_index_outside_a_repository_is_refused(tmp_path):
    with pytest.raises(ContextError, match='cannot list instructions/homes from the index'):
        layout_homes(tmp_path, 'index')


def test_a_home_directory_with_an_invalid_name_is_a_problem(layout_repo):
    root = layout_repo
    (root / 'instructions/homes/Not_A_Home').mkdir()
    assert any("invalid home name 'Not_A_Home'" in problem for problem in check(root)[0])
