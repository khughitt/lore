---
name: curate-docs
description: Use when asked to review, curate or audit a project's documentation (README, AGENTS.md, subsystem guides, reference documents, root-level guides) for drift, completeness or clarity (`/curate-docs`), or when a documentation-review task names the rubric; never part of the session protocol.
---

# curate-docs

**Rubric version 10.** The note names it, so a later pass can tell which criteria a
project was last judged against.

One pass judges one project's documents against the rubric below and records what it
found. It edits prose only to shorten or correct; every structural change, deletion of
a section (except one criterion 4 finds restated from the global layer), or addition
of content is a proposal. It creates at most one task during the review, the project's
documentation review task, and never closes one. Invoke deliberately:

    /curate-docs [--project <prefix>]

Default: the current project. The mechanical checks (`ops-docs check`, `ops-check`)
judge shape, regions, budgets, paths and type markers; this pass judges what they
cannot: whether the prose is true, complete for its reader, and earning its lines,
and, in a project that has adopted the document-types standard, whether each typed
reference carries what its declared type requires (criterion 12). A pass is
curation, not a review round of an artifact under approval: it writes no `review:`
outcome-measure note.

## 1. Root, revision, mechanical

During setup, assign one run ID with
`python3 -c 'import uuid; print(uuid.uuid4().hex)'`. Keep it with the requested
scope and filters, UTC start (`date -u +%Y-%m-%dT%H:%M:%SZ`), reviewer and initial
code and records revisions from steps 1–2 (full IDs where available). Preserve these in the
private handoff across interruptions. Reuse them for publication retries.

1. **Where.** Resolve the project through the tracker, never by walking the tree.
   `--project` given: that project's row in `tasks projects` (JSON) carries `checkout`,
   the code checkout, and `records`, where its task records live. Otherwise `tasks
   where` prints the same two fields for the project the current directory belongs to.
   They differ for a linked project, whose registered root is a records overlay. Every
   `git`, `ls` and `grep` over code and guides, and every mechanical check, runs in the
   checkout (`git -C <checkout> …`); every `tasks` command runs from it too (`tasks -C
   <checkout> …`, which opens the linked project where there is one); a read of record
   files uses `<records>/tasks/*.md`.
2. **Revision.** `git -C <checkout> rev-parse --short HEAD`; `git -C <checkout> status
   --porcelain`. The note records the commit and, when the tree has changes, `dirty:`
   with the covered documents among them or `none covered`. The pass judges the
   working tree.
3. **Mechanical first.** Run the project's vendored `python3 tools/ops-docs check`
   (ops itself: `python3 bin/ops-docs check`) and `python3 tools/ops-check`. Record
   each exit status and, when non-zero, one phrase per finding. Do not run an absent
   checker: record `mechanical: <checker> absent: guide contract not adopted`,
   combining checker results in the note's one `mechanical:` segment. Missing guide
   contract files count as one mechanical finding per project, however many are
   absent, included once in `unresolved`; continue the prose review. When
   `identity.toml` is absent, criteria 1, 2 and 11 record
   `not judged: no identity.toml`. Route the adoption finding through §5.
   A mechanical finding is
   not a rubric finding: it is fixed by `just docs` or by editing `identity.toml`,
   named in the note's `mechanical:` segment, and never hand-edited by the pass.
   `ops-docs` v5's document-type findings (the `[documents]` declaration, marker
   grammar and position, required headings, a marker on a decision record) are
   mechanical too: the project edits the marker, not the pass, and a document the
   check reports without a parseable marker is `not judged: no marker` under
   criterion 12 rather than judged against a guessed type.

## 2. Documents covered

Read these in order; the note lists exactly what was read. Root and subsystem
guides are read whole; reference-document sampling is defined below.

- **Root guides:** `identity.toml`, `README.md`, `AGENTS.md`.
- **Declared subsystem guides:** for each directory in `identity.toml`'s
  `subsystems`, its `identity.toml`, `README.md` and `AGENTS.md`.
- **Other READMEs:** `git ls-files '*/README.md'`, less the declared subsystems and
  the excluded directories below. Place each by what the tree records about that one
  file, never by a directory name other than `vendor/` or by a copied file beside it.
  A README this repository's own history added is **maintained here**, unless its text
  or a commit (one that syncs or vendors it) says it came from elsewhere. One that says
  so is still maintained here when tracked code, a test or another guide refers to it as
  this project's; otherwise its ownership is unsettled.
  The first that applies:
  1. **Copy.** A submodule, a `vendor/` tree, or a tracked list that names this
     path as adopted from elsewhere, such as a vendoring manifest (a commit message is
     not one). For the files ops publishes into every project,
     `tools/README.md` among them, the list is `SOURCES` and `BROADCAST` in the ops
     checkout's `src/ops/vendored.py`, and the file is a copy when it matches that source
     at any commit, current or older (`git -C <ops> log --oneline --find-object=<its
     blob> -- <source>` prints one). A project's own file under a listed name is not.
     Not covered; name the record under `excluded:`.
  2. **Payload.** A tracked publishing source in this tree names this exact path as a
     file it copies unchanged into other projects. Covered under criteria 8 and 9 for
     its reader, the consuming project, and never under 11. Listed
     `<path> (payload, <mapping file>)`.
  3. **Pointer.** It only sends the reader to another guide. Not covered.
  4. **Local notes.** Maintained here, and it describes the files beside it or says how
     to look after them (fixtures, samples, recorded data), rather than a component
     people run or build on. Covered under 8 and 9 for whoever uses or maintains those
     files, and never under 11, even when the files are copies. Listed
     `<path> (local notes)`.
  5. **Undeclared guide.** Maintained here, and it describes a component with its own
     layout, setup or usage. Covered under 8 and 9, and raises 11. Listed
     `<path> (undeclared)`.

  One that fits none is not covered: name it under `excluded:` with the reason. When
  the reason is unsettled ownership, ask who maintains it under questions. When the
  record's other side is outside this checkout, judge what the tree shows and record
  parity with that source as unverified.
- **Reference documents and user guides:** files under `docs/`, and tracked top-level
  `*.md` files the root README links, that describe current behaviour and are not dated
  decision records. A README link is one whose target is that file, by a relative path or
  by a URL to this repository, with or without an anchor: a bare mention does not count,
  nor does a link to another repository's file of the same name. Judge a root file by
  what it holds and says of itself, not by the link or its name; a changelog, a history
  or a licence file does not qualify. This bullet adds no root `README.md`, `AGENTS.md`
  or `CLAUDE.md` and no root file the README does not link:
  only the other bullets decide whether and how those are judged. Any other linked root
  file left out is named under `excluded:` with its reason, unless the type set below
  covers it. Excluded by directory or filename, each named in the note with its
  reason: `docs/specs/`, `docs/plans/`, `docs/designs/`, `docs/notes/`,
  `docs/archive/`, `docs/superpowers/`, any dated filename (`2026-…`), `vendor/`,
  submodules, and any file the README bullet's copy test finds is a copy; an exclusion
  wins over a link from the README. Of what remains, read first the documents the root
  README links, then the rest by path, with an 800-line reading budget for reference
  documents. Read documents of at most 300 lines whole when they fit the remaining budget.
  For longer documents, read complete sections in document order while they fit; record
  the headings and line ranges actually read under `covered:` and the remaining ranges
  under `excluded: unread`. If the next document or section cannot fit, stop reference
  reading and leave the rest unread. The next pass reads previously unread material before
  resuming the README-first order. Carry unread ranges forward across reviews, not only
  from the latest note, until each has been read once. A section over 800 lines
  never fits: pass over it and go on, leave it unread apart from any passage criterion 8
  sends you to, and name it under questions as needing a separately scoped read. For every
  covered document over 300 lines, name the sections read, even when all were read. The
  root guides and subsystem guides above count against no budget; a linked root file
  counts against this one. Criteria 8–10 judge only read sections; an unread portion
  receives only criterion 10's self-date check (last content change against its own
  freshness marker, §3), not a behaviour judgment; one without a marker is `not judged:
  unread`. A partial read never establishes that the whole document is complete or
  current.
- **Type set (adopted projects):** when the root `identity.toml` carries a
  `[documents]` table, criterion 12's set is exactly the standard's: every tracked,
  top-level, undated `docs/*.md`, plus each path the table declares under
  `references`, including one outside `docs/`. A `README.md`, `AGENTS.md` or
  `CLAUDE.md` is never in it, declared or not. A member the reference bullet above
  already covers is listed `<path> (typed <N>)`, N being its marker's version, or
  `typed none` when the mechanical check reports no parseable marker; a declared
  path, or a location member the reference bullet does not cover, is read for
  criterion 12 alone, after the reference reading order and within the same
  800-line budget, and listed `<path> (type set, typed <N|none>)`; this bullet gives it
  no other criterion. A nested
  reference that is not declared, and every document of a project without the
  table, gets no type judgment; the other criteria keep their scope either way.
  Criterion 12 judges only read sections, like 8–10, and a member left unread is
  `not judged: unread` there. The current standard version is the newest entry
  under `## Versions` in ops's `docs/document-types.md`, read from the ops
  checkout `tasks projects` names (§5 resolves it the same way); the note records
  it as `standard:`.
- **Authority documents:** each `identity.toml` `authority` path is judged under
  criterion 2, whatever directory holds it, including an excluded one: its head and
  status lines, not the body. Being an authority path adds criterion 2 and takes away
  nothing another bullet gives, at the root and under `docs/` alike: `README.md` is
  still a root guide, a reference document still gets 8–10, a type-set member still
  gets 12. One that no other bullet covers gets criterion 2 alone. Listed
  `<path> (authority)`.
  For criterion 3, consult relevant intent passages in linked authority and task/source
  records as evidence; that read does not add excluded documents to the judged coverage.

A document that several bullets cover is one `covered:` entry with its labels joined by
commas, `authority` first (`docs/charter.md (authority, typed 1)`), judged under every
criterion those bullets give it.

The global-layer project (lore, whose `instructions/AGENTS.md` is the file every
session loads) is read like any project for its root guides, and under criterion 5
only for that generated file. For annotated global text, read structured provenance
before tracing origin manually:

1. Read `instructions/AGENTS.manifest.json` at the registered lore checkout. Resolve
   the fragment owner, rule/clause IDs, record path and delivered byte ranges. Check
   the artifact hash and the subject slices against their hashes, then compare the
   exact current source text (without rule markers). Clause offsets in the manifest
   address artifact bytes; sidecar selectors address bytes within a retained rule.
2. Read the sidecar at its stable record path and select the retained revision whose
   hash matches the current subject, not merely the last revision. Check clause
   text, hash and parent binding. The manifest does not hash the sidecar: it locates
   evidence that may have grown since delivery. Read its events, sources, searches,
   purpose, incidents and assessments, following supporting locators read-only.
   For corrected claims, read current `history[].event_contributions`, correction
   events and full `conflicting-correction` details: target event, dimension, all
   corrections and remaining tips. Withdrawn/conflicted components do not contribute;
   independent authorship/adoption remain separate. Retained positive claims are
   historical evidence, not automatically active. For a known corrected claim, an
   older report without contribution state cannot establish current eligibility,
   even when policy hashes match. Read the current correction graph; if inaccessible,
   record effective state as unverified rather than reuse an old positive assertion.
   Unavailable original evidence retains its access limitation and does not restore
   a withdrawn component. No reviewed-project command is run to recover this state.
3. Keep each claim's subject, role, evidence quality and binding: clause authorship
   never establishes whole-container authorship; user-supplied agent wording stays
   agent-authored. Scope authorization, exact-current adoption, stated purpose,
   current applicability and measured effectiveness are separate. A warning headline
   cannot replace these details; `unknown-origin` can mean missing current adoption
   even when authorship is recorded. A supplied full report is reusable only for its
   identified subject hashes, context and evidence snapshot.
4. Reuse retained bounded searches with their scope, cutoff, exclusions and unresolved
   questions. Start another Git/task/session search only for an identified gap or
   new question; name its additional scope instead of repeating a completed search.
   Unannotated/external text, unavailable records or unmatched hashes take the manual
   trace below. Historical claims remain evidence for their recorded revision, not
   current adoption or current assessment. Unavailable originals stay unavailable;
   distinguish inspected excerpts/derivatives from raw evidence and do not claim
   re-verification. Missing evidence never establishes absent intent.

The historical audit, `docs/instruction-provenance.md` in lore's records directory
(`tasks where` in lore names it), is secondary evidence for that manual fallback,
checked against the current rule. Read data only: no assembler, provenance, refresh
or repair command is executed by this pass. Record stale or missing bindings for
the owner to repair; keep the existing rule-removal gate.
A finding names the owner and source in `instructions/AGENTS.manifest.json`:
lore-owned rules resolve to their `instructions/fragments/` source; the Projects /
Feedback owners fragment resolves to ops, whose identity declarations and renderer
own it. A rendered copy in lore does not make lore its owner. For a global rule,
"the tree" means the registered checkout of the component or tool it governs,
or its host installation and source records, not just lore or the fragment owner.
Inspect those sources read-only; do not execute the governed tool. Unavailable
sources leave existence uncertain, not evidence of retirement or a lapsed purpose.

Drift is judged by reading the tree: `ls`, `git ls-files`, the justfile, the package
manifest, the module list. During the review phase, through the pre-edit snapshot
or final review note in §5,
the pass runs nothing the judged documents describe: no example, no test, no tool
of the project. It runs §1's setup and mechanical checks, read-only Git and file reads
that gather §2's and §3's evidence (`git log`, `git ls-files`, `git diff`, `git show`,
`grep`), and tracker commands: §2's and §3's lookups and §5's.
Permitted edits follow in the separate edit phase (§4).

## 3. The rubric

Each criterion names its evidence and the verdicts it can produce. Verdicts are the ones
`curate-tasks` uses: `keep` (nothing to change), `refined` (edited in the pass; meaning
unchanged or a fact corrected), `stale` (the text contradicts the tree or its own
authority, or omits an orientation its reader needs, criterion 8; proposal in the note),
`decision` (a choice the human owns; proposal in the note). A `refined` edit the pass may
not make (§4) is recorded as `proposed` with the edit. A pass that reaches no verdict on
a criterion writes `not judged: <why>`.

A **finding** is one defect with one fix. Several documents sharing a defect and its
fix (six pages whose `updated` date lags, one check that would catch all six) are one
finding; two defects in one document are two, `proposed` edits included, though several
findings may land in one commit. A finding may surface under more than one criterion
(a claim that is criterion 9 in the README and criterion 10 in a runbook): each
criterion's line in §6 names it, the note and the resolution carry it once.

**Removal provenance.** Every removal a pass proposes or considers, under any criterion
(a deleted sentence or section, a removal candidate), states three things apart: the
text's origin (`user statement`, `agent proposal` or `unknown`, with what was searched),
its current purpose (the failure, preference, boundary or intent it serves, and whether
that still holds), and the pass's judgment of its merit. Origin does not settle merit,
and merit does not erase or reassign origin. An agent proposal later adopted by the
user stays `agent proposal (adopted: <evidence>)`; adoption does not reassign its
origin. A standing user preference is one the user stated or adopted. A purpose
stated in the rule itself counts as recorded: distinguish that stated purpose from
evidence that it still holds. Use §2's structured evidence first when available;
its manual fallback traces the guide's git history, the task and source records it
cites or that name it, and the filing session where a record carries a session stamp.
Missing origin, incident or effectiveness
evidence is recorded as such and is never part of a removal's rationale; neither is a
shorter document, a simpler rule set, or the pass's taste differing from a standing
user preference. Taste alone is no evidenced defect in other text either. A removal's
rationale names, with its evidence, what makes the text wrong or unneeded now: for
example, it contradicts the tree or its authority, restates the global layer, is
progress prose with no guidance,
or serves a purpose that has lapsed. The note's entry for the removal carries
`[origin <value>, purpose <…>]`, with no `;` inside; search details go in the
review note (§5). Questions with unknown origin or purpose also carry the search
context in §6.
Whatever criterion finds it, a proposal to delete a rule (a sentence under Rules, or
any rule in lore's generated file) takes criterion 5's route: a `decision` removal
candidate, or a question when its origin or purpose is unknown, and never a `stale`
or `proposed` finding filed as a task before the human rules. This includes pure
progress prose under Rules (§3 criterion 3). A correction keeps the rule when it
preserves its obligation or constraint, including replacing a deleted tool with a
recipe that performs the same required operation; dropping that obligation or
constraint is a deletion. A reason cured by such a correction belongs to criterion 9,
not a removal candidate under 5: use 9's correction route. Criterion 4's deletion of
text the global layer already carries keeps its own route. For a deletion routed to
questions, record `not judged: <finding criterion>: <rule> — origin unknown`,
`purpose unknown`, or `origin and purpose unknown` as applicable, and put the
reason and searches in §6's questions; do not file a finding task before the ruling.

**Freshness markers.** A date in a document is one of three things, told from its wording:

- a **freshness marker** says when the text was last true or revised: a front-matter
  `updated`, "updated", "as of" or "last reviewed" with a date, or the dated heading of
  a current-state section;
- an **event date** says when something happened or began: active or in service since,
  adopted, introduced, landed, deprecated on. It stays true however often the text
  changes, so it never makes a document stale by itself;
- a date whose kind the wording does not settle, such as a bare `Status: <date>`: record
  `not judged: <2 or 10>: <document> date kind unclear (<the line>)`.

Only a freshness marker enters criterion 2's comparison or criterion 10's self-date
check, and it speaks only for the text it covers. One for the whole document (front
matter, or a line of its own at the head) is compared with the document's last content
change. One for a passage (a dated section heading, a table or count given "as of" a
date) is compared only with later changes to that passage.

**Root and declared subsystem guides (ops `docs/project-guides.md`), judged once per guide
set, the root's and each declared subsystem's own `identity.toml`, `README.md` and
`AGENTS.md`:**

1. **Identity fits.** The purpose says what the thing is; the abstract says what it does
   and for whom; neither restates the other. Evidence: the two strings in
   `identity.toml`. `refined` with the rewrite, or `keep`.
2. **Authority is named and current.** Each `authority` path is the document that decides
   what is built, and its status line is not older than the last landed goal. The status
   line is the document's newest freshness marker for the whole document or its
   current-state section; a document with none, or with only event dates, is
   `not judged` here. The last landed goal is the newest `done`
   task whose record names the document (`tasks -C <checkout> list --status done --sort
   updated --plan <path>`, then `--ref <path>`; a spec link has no list filter, so `grep
   -l '<path>' <records>/tasks/*.md` finds those records, read with `tasks show`); when
   none names it, the newest `done` task, and the verdict says so. `stale` naming the goal
   and the newer entry, `keep`, or `not judged` when the pass cannot tell whether the
   document was meant to record that goal.
3. **Intent and capability stay distinct from progress.** When a passage describes an
   initial slice, provisional limit or future direction, read its linked authority and
   relevant task/source records for intended scope before proposing a rewrite. Keep the
   intended direction and the limit's provisional meaning beside tree-verified current
   capabilities. Such a constraint grounded in recorded intent is guidance (`keep`);
   a shorter rewrite is `refined` only when it preserves both meanings (§4 still applies).
   The code establishes current capability under 9, not the project's eventual scope.
   When intent is unavailable or records conflict, record `not judged` on intent with
   the missing or conflicting evidence under questions; continue capability checks.
   A proposed change to intended scope is a `decision` for the human.

   Pure progress/history prose ("X is implemented", "as of <date>", "in progress",
   dated measurements) is removed when it supplies no operating guidance or intent
   distinction. In the README the rendered `ops:status` region is exempt. A failure a
   rule cites (a commit, task or cut id) is guidance, not status. Evidence: the text,
   recorded intent and tree. `refined` when deleting a word or clause leaves true
   guidance and preserves the scope/capability distinction; otherwise `stale` with
   the proposal: delete the pure progress claim and, when it says something the tracker
   or a dated note does not, file or move it there. Either deletion follows the
   removal-provenance clause.
4. **Nothing the global layer already says.** No section restates the tasks skill, the
   worktree rule, the commit conventions, or a profile's instructions. Evidence: the text
   against the global `AGENTS.md` the session loaded and the tasks skill. `refined` with
   the section deleted, the line count saved and the global section that carries its
   purpose (removal-provenance clause). Text that fails here is not judged again
   under criterion 5.
5. **Every rule has a failure — baseline and Rules changes.** Run this on a guide
   set's first review and when its Rules text changed since the last completed review.
   Read that review's commit from the reusable review task and compare the Rules text
   with the working tree; for lore's generated global file, compare the whole file.
   If the earlier revision or coverage cannot establish a baseline, run it now.
   When the baseline is established and Rules are unchanged, record
   `not judged: Rules unchanged since <sha>`. When running it, each rule (a sentence
   under Rules) names, or the pass
   finds in §2's retained evidence or its bounded manual fallback: `git log`, a retro note, or a task (`tasks -C <checkout> search "<phrase>"`,
   `grep -ril <word> <records>/tasks/`), the failure it prevents. Trace each rule's
   origin and purpose (removal-provenance clause), reusing prior searches as §2 says.
   A rule is `keep` whatever its
   origin unless the pass finds an evidenced reason against it under that clause. A
   rule with no found failure has `no incident recorded`, which is never part of such
   a reason; nor is an unrecorded purpose (purpose `unknown`) or a difference of taste
   with a standing preference. A fixed incident does not
   end a purpose; a purpose lapses only when what the rule governs (a component, tool,
   path or condition) no longer exists in the tree or its authority. A purpose that
   still holds does not cancel an evidenced reason against the means the rule
   prescribes (its check never sees what the step changes): merit is judged apart
   from purpose and origin. With such a reason, a rule whose origin and
   purpose the pass can state is a removal candidate carrying both; when either is
   unknown, the rule is `not judged: origin unknown`, `not judged: purpose unknown`, or
   `not judged: origin and purpose unknown`, as applicable, and goes to §6's questions
   with the reason and what was searched. Rules kept with `no incident recorded` are
   listed by short name, grouped by origin with `|`
   between groups and no `;`, in the note's `keep:` segment even when criterion 5 has
   other verdicts; keep their search details in the note too. Evidence: the search
   and the trace. `decision`: the
   rule is a removal candidate for the human, never deleted by the pass.
6. **Budget — mechanical only.** Record `not judged: retired in v2, budget checked
   mechanically`. §1 records `ops-docs check`'s line-limit findings. It does not judge
   whether sections earn a declared raise; v2 retires that separate prose judgment.
7. **Projections agree.** README and `AGENTS.md` do not contradict each other on setup,
   gates, or layout. Evidence: the two texts. `refined` with the correction, or `stale`
   when the tree disagrees with both.

**Completeness and facts, every covered document:**

8. **Complete for its reader.** Four questions, answered from the document and what
   it links: can a reader tell what the project (or subsystem) is; get started; perform
   its main workflows; find the deeper reference for each? Evidence: the answers, with
   the link followed. `stale` or `refined` naming the missing orientation. Completeness
   is judged by these needs, not by enumeration: a README need not list sixty modules,
   and an unlisted directory is a finding only when a reader needs it for one of the
   four. A layout table that names one module of sixty misleads and is `stale`.

   To answer the workflow question for the root guide, trace at least one main workflow
   backwards. Pick one the project's purpose or a tracked operator contract supports,
   find the public recipe, launcher or subcommand that performs it and an input it
   cannot run without, then follow the starting guide and its links to the text that
   tells the reader both. Prefer a workflow the guide does not mention, if there is one.
   Instructions under another name count. Name the workflow in the note's `traced:`
   segment, whatever the verdict. A gap is `stale` on the starting guide and names the
   reader, the step they cannot do, the evidence and that guide; propose the step or link
   there and leave a new document as an option. Text that contradicts the source is 9, not
   a gap. A name no guide mentions proves nothing by itself: a helper with no current
   caller or reader is no finding. When the text that would answer is unread, or the
   intended reader is unclear, it is a question, not a gap. In a linked file too long to
   read, search for the command, its input and the workflow's subject, then read the
   passages found within the reading budget and name their ranges in `traced:`; they
   serve this trace only and stay unread for 9, 10 and later passes. Passages that name
   the input without saying how to get it, or a file that is plainly about something else,
   leave the gap standing. A miss in an unread file that could hold the instructions does
   not.
9. **Facts match the tree.** Every named path, command, recipe, module, package name
   and primary-implementation claim exists or holds in the tree. Evidence: `ls`,
   `git ls-files`, the justfile, the manifest. Compare documented tables and command
   lists directly with their tracked source (key definitions, CLI-help source, justfile
   `*_cmd` values); read the source rather than executing the CLI. Check each named
   path, recipe and package against the tree. A contradiction is a defect: `refined`
   when one word corrects it (`npm install` where the lockfile and justfile say `npm
   ci`), `stale` when the claim needs rewriting. Wording the pass would merely prefer is
   never `stale`: it is `refined` when shortened in place, otherwise `keep`. A fix
   that would delete a rule takes the removal-provenance clause's rule-removal route.

**Reference documents and user guides:**

10. **Updated by the change that altered its behaviour.** For each document: the last
    commit touching it (`git -C <checkout> log -1 --full-history --format=%h -- <doc>`,
    so a merge that resolved a conflict in it counts), then the commits since that
    touch the paths, commands or modules the document names (`git -C <checkout> log
    <that>..HEAD --stat -- <paths>`). Read each such diff. `stale` naming the
    commit when behaviour the document describes changed. A document whose own
    freshness marker is older than the last content change to the text it covers is
    `stale` under its own rule, and an event date never is; an edit that only retargets
    a link or anchor is not a content change. `keep` otherwise.

**Coverage:**

11. **Guides are declared where they exist.** An undeclared guide (§2) means the
    mechanical checks never read it; that is how a stale subsystem README passes every
    gate. Evidence: `identity.toml` `subsystems` against the undeclared guides found.
    `decision`: declare the subsystem (its own `identity.toml`, `README.md`,
    `AGENTS.md`) or reduce the file to a pointer. A payload, local notes and a
    README of unsettled ownership (§2) raise no decision here: neither option fits them.

**Document types, every read member of the type set (§2), in a project that
declares `[documents]`:**

12. **Typed references carry what their type requires.** The rules are the
    document-types standard's (ops `docs/document-types.md`, sections "Types and
    required content", "Marker and hybrids" and "Evolution"); cite them by the
    version judged, never restate them, and leave marker grammar and required
    headings to the mechanical rule. Each document is judged against the version
    its marker names; a marker naming a version the standard's `## Versions` does
    not list is `not judged: unknown version`. Check that the opening paragraph
    says what the document covers and links each related reference; that the
    version clause is what the standard requires of each declared type, and that
    a guide claims none of its own; that each declared type's required content is
    present in the sections carrying that type; that a hybrid meets the standard's
    keep-or-split rule; that the size guideline is met or the excess is contract
    detail; and that the text describes current behaviour, not decision history.
    Evidence: the standard at the version judged, the marker, the read sections,
    and the linked references. `refined` when a word corrects the coverage
    statement or version clause; `stale` when a coverage statement, a related
    link, a version clause or a type's required content is missing or wrong,
    naming the type and what is absent; `decision` for a split the standard's rule
    calls for, written `split proposal (<types>, <lines> lines, <why>)`, for a size
    overrun the content does not justify, and for markers older than the current
    standard, written once per project with the oldest marker's document in the
    head slot and every other such document inside the parentheses (`decision:
    <doc>: stale standard (document types <marker> -> <current>, migrate together[
    with <doc> <marker>, …])`): a migration proposal, never a failure or a
    mechanical finding,
    and never counted in `unresolved`. No `;` inside a criterion 12 entry. `keep`
    otherwise; `not judged: not adopted` in a project without the table, and `not
    judged: no marker` or `not judged: unread` as §1 and §2 define.

## 4. Edits

After the pre-edit snapshot in §5, permitted corrections enter a separate edit phase.
When running in the project's own checkout, create or reuse an editing worktree
under `.worktrees/` under the global Git rule, hydrate it and satisfy that rule's
policy-appropriate baseline before editing. Make the edits there, run the project's
gates and any test that reads an edited README as input (search the project's test
sources for its name), and land one `docs:` commit, integrated as the profile allows.
The review-phase execution bound does not restrict these setup and verification
commands. When the route is unavailable (a required setup or test route is undeclared,
or setup, baseline or gates fail), record each unlanded edit as `proposed` with the
reason in the final review note and resolve it through §5. Finalize that note only
after the edit outcomes are known. From another project
(`--project`), record edits as `proposed` the same way: the owning project edits its
own tree.

An edit shortens or corrects; it never adds a section, reorders, or deletes a rule,
except text criterion 4 finds restated from the global layer. A version clause, a
related link or a type's missing content is an addition and so a proposal; a marker
is mechanical (§1).

## 5. The review task and its notes

The project's documentation review task is the record every pass reuses. File or
find it with one idempotent command (same `--source` and title return the existing id
as `action: "reused"`; a review whose title was shortened keeps "Documentation review"
as its `long_title`, and still matches):

    tasks -C <checkout> add "Documentation review" --source curate-docs --tag docs \
      -p 3 --size s --complexity low --process direct \
      -b "The reusable record of curate-docs passes over this project: one note per pass naming the rubric version, commit, documents covered, exclusions and findings by verdict; resolution of findings is recorded apart from the review. Never closed by a pass; ops owns its lifecycle."

`standard:` names the current document-types version the pass judged against
(§2), or `not adopted`; each typed document's own marker version sits in its
`covered:` entry, so a later pass can tell which rules each was held to.

It is the only task the review creates. Record the pass without claiming it. If this
pass started it, run `tasks -C <checkout> edit <review-id> --status todo` before
closeout, and check `tasks -C <checkout> show <review-id>` confirms the claim was
released. Never take over another session's claim. Leave its priority and body to
ops, which owns its lifecycle. Write exactly one final review note, one line,
segments in this order. When attempting an edit phase, first preserve a snapshot
using the same template with the prefix `curate-docs: snapshot; rubric v10` instead
of `curate-docs: rubric v10`. List pending edits as `proposed`, counted in
`unresolved`, never as already `refined`. This snapshot ends judging and permits
§4's edit phase; it is not the final review note. After edit outcomes are known,
write the final review note with the original judged commit and coverage, landed
edits as `refined`, unlanded edits as `proposed` with their reasons, and the actual
unresolved count. Without an edit phase, write the final review note directly.
Only the final review note feeds resolution and acknowledgment.
An empty segment is omitted. `keep:` lists the criteria whose verdict was `keep` on every
document they judged; a criterion with mixed verdicts appears only under the others,
except criterion 5's `no incident recorded` list. When that list follows, omit 5
from the preceding criterion numbers, even when every rule was kept; write 5 once.
`unresolved` counts the `stale`, `proposed` and mechanical findings; decisions wait on
the human and are not counted.

    tasks -C <checkout> note <review-id> "curate-docs: rubric v10; standard: document types <N>|not adopted; commit <sha>[ dirty: <covered paths|none covered>]; mechanical: ops-docs <rc>, ops-check <rc>[: <finding>, …]; covered: <path>[ (<labels from §2, joined by commas>)][ sections: <headings and line ranges>], …; excluded: <dir or path>: <reason>, …[, unread: <paths>]; provenance: <subject IDs/hashes, evidence/search refs reused, access or binding gaps, additional search scope>; traced: <workflow>[ (passages <path ranges>)], …; keep: <criterion numbers, omitting 5 when its list follows>[ 5 (no incident recorded, origin <value>: <names> | …)]; not judged: <criterion>: <why>, …; refined: <doc>: <what>, …; proposed: <doc>: <edit>, …; stale: <doc>: <what>, …; decision: <doc>: <proposal>, …; unresolved: <n>"

Review completion and finding resolution are separate states: after the final review
note above, write the resolution note below. After the final review note,
for each `stale`, `proposed` and mechanical finding: reuse the open task that owns it
(`tasks -C <checkout> search "<literal path or distinctive phrase>"`, `tasks -C <checkout> list --tag
docs`; avoid broad terms such as `AGENTS.md` alone), adding one note on it
(`curate-docs: <review-id> at <sha> confirms: <what>`), or file
one in the owning project with `--source <review-id> --tag docs -p 3 --size xs
--complexity low --process direct`, sized up when the fix is larger. A closed owner is
not reused; when the finding shows that closed work fell short, the new task's first
note is the `concerns:` line the global instructions define. One task per finding as
§3 defines it; unrelated findings are never bundled. Then one resolution note on the
review task:

    tasks -C <checkout> note <review-id> "curate-docs: resolution; <doc>: <what> -> <task-id> (reused|filed); …; decision: <n> awaiting the human"

A resolution note holds only those two item forms, because obs rejects the whole note
otherwise. Nothing else goes in it: no ruling, no question, no remark. `<n>` counts
decisions only; questions stay in §6. A finding about this rubric or the tooling is not
a finding about the project: file it with `tasks feedback` under the global Feedback
rules and name its id in §6's summary.

For missing guide-contract tooling, reuse the project's open guide-contract adoption
task, or file one when none exists, rather than a separate task for each absent file.

A `decision` finding is filed as a task only after the human rules on it; until then
it lives in the review note. When the human rules on a decision, or answers one of §6's
questions, then or in a later session, file or reuse the task the ruling calls for as
above and write one ruling note on the review task, leaving the earlier notes as they are:

    tasks -C <checkout> note <review-id> "curate-docs: ruling <review-id> at <sha>; <doc>: <ruling> -> <task-id> (reused|filed); <doc>: <ruling> -> declined; <doc>: <answer> -> answered"

`<sha>` is the commit the review note judged. One item per decision or question ruled
on. `declined` is a proposal the human turned down; `answered` is a question whose
answer calls for no work. Neither gets a task. Items still open are left out and stay
with the human. Put no `;` or `->` inside an item's text.

After both notes and the finding-owner handoffs, acknowledge every completed pass,
including a direct invocation outside the weekly generator. Open finding tasks and
human decisions keep their recorded owners; acknowledgment records the pass, not
their resolution. First confirm the review record has no live claim as above.

Resolve the reachable `ops` row's `checkout` through `tasks projects` (JSON). From
that registered checkout, using its configuration, run:

    python3 bin/doc-review --acknowledge-only --project <prefix> --dry-run

Inspect the exit status, the reviewed project's row and proposed writes: only that
project may receive acknowledgment writes, with no replacement selections. If the
preview succeeds and acknowledges this pass, run the same command without `--dry-run`.
Inspect its exit status and actual result, then `tasks -C <checkout> show <review-id>`.
A successful acknowledgment leaves the reusable record P3/todo; a future configured
eligibility floor is its defer date. Confirm it is absent from
`tasks -C <checkout> ready` while deferred. The date or a later generator-observed
commit trigger makes it eligible again.

Report command errors, unreachable ops, skipped/in-progress rows, or an unusable
review note as acknowledgment blockers with the next action and owner; a live claim
is not dormancy, and another session's claim stays untouched. If the configured floor
has already expired, acknowledgment leaves the task undeferred: report that it may
remain ready. An already acknowledged pass needs no repeat writes; report the
observed state. Keep the generator's settings and use only acknowledgment mode.

### Publish the completed review

After the final note, track publication separately from resolution, confirmation,
handoffs and acknowledgment. Complete the sequence above where possible even if
publication fails. Publish even if a later step is blocked. A preliminary snapshot
or an open review earns no date. For a terminal incomplete attempt use
`partial`, null completion and the available evidence with explicit gaps
instead of a final note.

Resolve a single registered ops root with `tasks resolve ops --json`. Require
`<ops>/bin/curation --version` to print `curation 1`. Follow the producer contract
and example in its `docs/curation-runs.md`, including first-use backup and host
checks. Use only the reviewed project's authorized records. Outside the review,
the recorder alone may create and close its reusable log.

- Freeze one observed v1 `docs.review` result for that prefix with the original
  run inputs, procedure `curate-docs rubric v10` and review ID as owner. Use
  `completed` and the final note's UTC `at` for completion. In `evidence` cite
  the review ID, exact note timestamp and SHA256 of the UTF-8 note text without
  an added newline. Verify the match by reading back the task. Preserve its
  original commit and dirty paths even after edits.
- Count sections eligible, selected, judged, excluded and skipped where known
  (null otherwise). List files and read ranges in native coverage. Explain
  partial reads, exclusions, unread portions, limited checks and criteria left
  unjudged in limits. Preserve the note's verdicts. Count actual changed and
  unchanged sections separately from proposals, human decisions and verified
  finding owners filed as of publication. Keep unresolved counts, resolution
  and acknowledgment state distinct.
- Keep the exact JSON in the authorized private handoff until confirmed.
  Run `<ops>/bin/curation record <result.json>`, then verify this ID with
  `<ops>/bin/curation last --project <prefix> --include-runs`. On failure,
  report the blocker and follow the contract's recovery steps. Retry only
  that input, never edits, notes, owner filing or acknowledgment.

## 6. Summary to the human

Lead with the pass outcome, the count of routine `keep` criteria, the review task
id, the commit judged, and the acknowledgment result (priority, status and defer
date, or blocker with next action and owner). Link the review task note (§5).
Then list only non-`keep` criteria and criteria not judged: one line each with its
number, **verdict**, and one phrase (or **not judged**: <why>). Routine `keep`
criteria stay in the note. Then the decisions that are the human's, grouped,
omitting empty groups:

- **removal candidates** (criterion 5, or any criterion proposing to delete a rule):
  the rule or section, its origin and current purpose, the reason for removal kept
  apart from them. Keep subject IDs/hashes where annotated, evidence and searches
  reused, access/binding gaps and additional search scope (§2) in the review task
  note (§5);
- **declarations** (criterion 11): the directory, and the two options (never a payload
  or local notes);
- **scope decisions** (criterion 3): the passage, recorded intent, proposed scope
  change and evidence; present it for the human's ruling before filing a finding task;
- **stale text** (criteria 2, 3, 7, 8, 9, 10, 12): the document, the claim, the
  evidence, and the task that now owns it;
- **type decisions** (criterion 12): the documents, their marker versions against
  the current standard, and the split, size or `stale standard` migration proposal;
- **proposed edits** (from another project; criteria 1, 3, 4, 7, 8, 9, 12): the
  document, the edit, and the task that now owns it;
- **questions**: anything the pass could not judge, including a rule with a removal
  reason but unknown origin or purpose, with the reason and what was searched; a README
  whose maintainer the tree does not settle; and a workflow whose instructions may lie
  in unread text.

When the human rules or answers, write §5's ruling note.

A pass with nothing in those groups says so in one line. Include the v1 closing
summary with project, activity, run ID, scope, filters, completion, sections
judged / selected / eligible, limits, action counts, evidence, log and attachment.
Separate open decisions, acknowledgment blockers and publication failures.

## Bounds

- The review creates one task at most, the review task. Findings become tasks in the
  resolution step, after the review note, one per finding.
- During the review phase, execute only what §2 lists: §1's setup and mechanical checks,
  read-only Git and file reads for evidence, and tracker commands; nothing from the
  judged documents is executed. After the pre-edit snapshot,
  §4's edit phase permits the required setup, baseline and gates; §5's acknowledgment
  commands follow the notes and finding-owner handoffs.
- Only covered documents are judged; a defect noticed in a decision record, a linked
  root file left out of the set or a copy is named in `excluded:`, not judged.
  Three exceptions, each for a document no other §2 bullet covers: an authority
  document under criterion 2 alone, an unread reference document under criterion 10's
  self-date check alone, and a type-set member outside the rubric's own reference set
  under criterion 12 alone. Partial reference reads
  cover only their recorded sections, and criterion 12 widens no other criterion's set.
- Prefer shorter. An edit that grows a document is a proposal.
- Keep defects apart from preference: `stale` is reserved for text the tree or its own
  authority contradicts, and for an orientation a reader needs and cannot find
  (criterion 8).

## Rubric history

Review the rubric in lore when a traced case has an explicit disposition (a ruled-away
finding or human correction), or a newly uncovered reader need: compare the case with
the rule and a correctly handled control, then record the outcome as application error,
workflow fix, criterion change, or insufficient evidence. The trigger starts a bounded
investigation, not an automatic edit; duplicate reports, preference rulings and
misapplied rules do not establish a criterion defect or a numeric review threshold.
Keep controller rulings distinct from recovered human intent. Before tuning a criterion
change, reserve a separate validation case (synthetic if no natural case exists),
disclose any absence of natural-case validation, and version the change here with its
rationale.

- **v1** (2026-10-23): criteria 1–7 from private ops records
  `ops/docs/specs/2026-09-22-project-guides-design.md` §8 at archive
  `a83536d369734fcf0cb2ad6b8c876e8f7d5dadb3`; 8–11 added for completeness by
  reader needs, factual drift kept apart from preference, reference documents, and
  undeclared guides. Deliberate departures from §8's text, each to be confirmed or
  reverted by the pilot: every criterion may return `not judged: <why>`; criteria 1–7 are
  judged per guide set, declared subsystems included; criterion 2 returns `not judged`
  for an undated authority document or an unattributable goal; criterion 2 compares the
  status line with the newest `done` task that names the document before falling back to
  §8's newest `done` task; criterion 3 covers the README as well as `AGENTS.md` (the
  README's rendered status region exempt) and dated measurements, exempts a rule's cited
  failure, allows `refined` where deleting a word or clause leaves true guidance, and
  names a dated note as a destination; text that fails criterion 4 is not judged again
  under criterion 5; criterion 5 reads a rule as a sentence under Rules, not a line,
  returns `keep` for a boundary rule that cites its authority document, and over lore's
  generated file is the provenance audit lore's `docs/` holds (§8 cites it as ai-9ec1eb);
  criterion 6 names `keep` explicitly. Two further departures: `proposed` is a fifth
  recorded verdict for edits the pass cannot make; lore's root `AGENTS.md` is judged
  under every applicable criterion, distinct from its generated global file. The ops
  pilot applied the seven source criteria plus completeness and drift before final v1;
  it did not test the final eleven-criterion skill end to end.

- **v2** (2026-10-24, lore-1e46ee): revised from ops-65a068's private ops records
  `ops/docs/notes/2026-10-23-doc-review-pilot-report.md` at archive
  `a83536d369734fcf0cb2ad6b8c876e8f7d5dadb3`. Three personal-profile
  projects yielded 24 actionable findings and 24 rejected candidates; the report
  gives no candidate breakdown sufficient to attribute false positives to each
  criterion. Low yield alone does not establish a defective criterion. The 40-line
  v1 dry run likewise gave no actionable 1, 6, 7 or 11 finding; its criterion 5 false
  positive on a design boundary prompted the authority-citation keep clause.

  Disposition of every recorded v1 departure from project-guides §8:

  | Departure | v2 decision and reason |
  |---|---|
  | `not judged` available to every criterion | Confirm: missing evidence must remain visible, distinct from `keep`. |
  | Criteria 1–7 per root and declared subsystem guide set | Confirm scope, with 5 conditional and 6 retired below: stale subsystem guides were a positive control. |
  | 2: undated authority or unattributable goal is `not judged` | Confirm: neither absence proves staleness; pilot supplies no contrary evidence. |
  | 2: document-linked done task before newest done fallback | Confirm: unrelated completions cannot date a document's authority; fallback remains disclosed. |
  | 3: README and dated measurements included; rendered status exempt | Confirm: pilot found dated gate history; generated status has its own check. |
  | 3: cited failures exempt; small deletions may be `refined`; dated note destination | Confirm: preserve rule evidence and useful history without leaving status prose in guides. |
  | 4 before 5, without judging restatements twice | Confirm: all three projects had restatements; one defect needs one resolution. |
  | 5: sentences rather than lines; cited design boundary is `keep` | Confirm: wrapping is not a rule boundary; the dry-run false positive supports the keep clause. |
  | 5: generated global file uses the provenance audit | Confirm and move the pointer into §2; resolve findings by manifest owner, including ops. |
  | 6: explicit `keep` for earned raises | Retire with the prose criterion, rather than revert: it never applied in the pilot. Mechanical limits remain in §1; their success is not an earned-budget judgment. |
  | Fifth recorded verdict `proposed` | Confirm: distinguishes an unmade edit from `refined`; cross-project edits must remain proposals. |
  | Lore root guide judged normally; generated global file under 5 alone | Confirm: these are now separate files with separate roles. |

  Further v2 decisions: keep 1–2 as quick checks and 3, 4, 7–9 in each pass;
  run 5 at baseline and after Rules changes (only decisions in the pilot); retain
  the criterion numbers so old notes remain interpretable. Criterion 9 now names
  source-table comparison explicitly. Long reference guides may be sampled by section,
  with exact coverage and unread ranges recorded; the pilot's partial CLI-guide read
  cannot stand for a whole-document review. Duplicate searches use literal paths and
  distinctive phrases. Retain 8's stub signal and 10–11: the pilot did not evaluate
  final v1's latter two criteria, so removal would be unsupported. These are bounded
  judgments from a small selected sample, not measured corpus-wide validation.

- **v3** (2026-10-25, lore-ae0e0b): criterion 3 distinguishes provisional constraints
  grounded in recorded intent from progress/history prose. crew-56ee1c's README edit
  (crew `9b45d43`) removed the first-slice qualification; the user's correction in
  crew-aaab30 asked to preserve both intended scope and delivered capabilities.
  lore-1d6126's seven-case study supports this bounded change, not a measured failure
  rate or review threshold. Rewrites retain intended direction and accurate current
  support together; missing/conflicting intent stays explicit and an intended-scope
  change needs a human decision, presented under §6's scope decisions before filing
  a finding task. Other criteria and their numbers are unchanged;
  date semantics and payload classification retain their separate tasks. Application
  probes are synthetic checks, not independent natural-case validation.

- **v4** (2026-10-28, lore-650b32): a §3 removal-provenance clause, cited by criteria 3,
  4, 5 and 9, makes every proposed or considered removal state the text's origin and
  current purpose apart from its merit, and keeps missing evidence and simplification
  out of the rationale. The lore pass at `209cf39` (lore-a4f7e2) recommended keeping the
  composition, explicitness, compatibility-layer, Unified and project-switch rules but
  classified them as criterion 5 `decision` removal candidates because no incident was
  recorded. After the user pointed out that a requested goal may be unimplemented rather
  than unwanted and asked for origin and intent to be assessed, the pass withdrew them;
  the user then added that origin and merit are separate questions. Criterion 5 now
  keeps a rule whatever its origin unless an evidenced reason stands against it (a
  difference of taste with a standing preference is not one), and a purpose that still
  holds does not cancel an evidenced reason against its means; a fixed incident does not
  end a purpose; a rule with unclear purpose and no reason against it is kept with
  purpose `unknown`; a reason against a rule whose origin or purpose is unknown is `not
  judged`, sent to questions; `no incident recorded` rules are listed in the note and on
  the §6 line, grouped by origin. A proposal under any criterion to delete a rule takes
  criterion 5's route, never a task filed before the human rules. Criterion 4 names the
  global section that carries a deleted section's purpose; the note carries each
  removal's origin and purpose, and §6's removal candidates carry both. Criterion
  numbers are unchanged. Application probes are synthetic checks, not independent
  natural-case validation.

- **v5** (2026-10-28, lore-780ce9): settles v4's deferred routing and labelling
  minors. Corrections preserve an obligation or constraint, including an equivalent
  replacement recipe; reasons they cure belong to criterion 9 rather than removal
  under 5. Pure progress prose under Rules still takes the rule-deletion route.
  Deletions routed to questions name their finding criterion in `not judged:`, with
  an explicit both-unknown label. The keep template writes 5 once. Adopted agent
  proposals retain their origin and record adoption; standing user preferences are
  stated or adopted by the user, and taste is excluded in the general clause. A
  rule's own stated purpose counts as recorded, distinct from its current validity.
  For global rules, existence is checked at the governed tool's registered checkout
  or host installation/source, with unavailable sources left uncertain. V4's default
  keep subsumes v3's authority-citation keep and environment facts; neither is an
  unconditional exemption from evidenced defects. Criterion numbers are unchanged.
  Application probes are synthetic checks, not independent natural-case validation.

- **v6** (2026-10-28, lore-cb5531): criterion 12 adds the semantic half of the
  document-types standard (ops `docs/document-types.md`, version 1; accepted design
  ops-ebff8f at `cda74ee`, §5.1–5.6 and §7, which assigns the semantic judgments to
  this rubric and the marker and heading rules to `ops-docs` v5). It reads exactly
  the standard's set in adopting projects (top-level undated `docs/*.md` plus
  declared references, guide filenames excluded whatever a declaration says), so a
  declared path outside `docs/` is read for it alone while criteria 8–10 keep their
  recursive scope and reading budget; it judges only read material, cites the
  standard by version instead of restating it, records that version as `standard:`
  and each marker's version in `covered:`, and reports an older marker as a `stale
  standard` migration decision, never a failure. Criterion numbers 1–11 are
  unchanged. Application probes (adopter, non-adopter, declared out-of-`docs/`
  reference, undeclared nested reference, hybrid, older marker) are synthetic
  checks, not independent natural-case validation.

- **v7** (2026-10-30, lore-827e48): §2 reads manifest bindings and sidecar subjects,
  retained sources and bounded searches before manual tracing. Stale hashes and
  unavailable/unannotated records use the explicit fallback; clause-only authorship,
  relayed agent wording and historical scope authorization cannot become whole-rule
  authorship or exact-current adoption. The note records subjects, reused evidence
  and search limits; criterion numbers and no-tool-execution/removal gates remain.
  Synthetic application probes cover these boundaries, not natural-case validation.

- **v8** (2026-10-30, lore-ca8021): §2 explicitly consumes correction contributions,
  dimension-scoped tips and conflict details. Stored positive claims and older
  reports cannot reactivate known corrected claims; inaccessible correction state
  stays unverified. The accepted correction design requires this recipe regardless
  of synthetic probe outcome. The v7 control already handled the supplied cases;
  before/after application probes do not establish behavioral improvement or
  natural-case effectiveness. Criterion numbers and execution/removal gates remain.

- **v9** (2026-12-19, lore-1acd68): §2's reference documents and user guides take in
  tracked top-level `*.md` files the root README links, when they describe current
  behaviour. A v8 pass (vdocs-581eda at `a0e3926`) left `overview.md`, the 314-line
  guide its README names as the place to start, under `excluded:` and judged no
  document under criterion 10; the user asked for root-level guides linked from the
  README to be covered. The link alone does not qualify a file: grain's README links a
  history that says it is not kept current. Linked root files share the reference reading
  order and 800-line budget, and criteria 8–10 reach them as written. One declared
  under `[documents]` is listed once, as `typed <N>`; criterion 12's set, an authority
  path's criterion 2 limit and the criterion numbers are unchanged. Application probes
  cover that natural case and a reserved synthetic transfer case, not corpus-wide
  validation.

- **v10** (2026-12-21, lore-67ed91): one release of eight traced gaps.
  - Dates (lore-97ac16): criteria 2 and 10 read only freshness markers. A pass flagged
    `Status: active since 2026-09-13` as stale because the text was edited later
    (dots-245e25); the controller rejected it, since the date says when something began.
  - READMEs (lore-d7c912, lore-906827): §2 places each README by what the tree records
    about that file. Excluding all of `tools/` hid a fixture's refresh notes whose
    test command verifies nothing by default (hq at `1f821c4`), and criterion 11 offered
    two options that fit neither those notes nor a README ops publishes unchanged
    into other projects (ops-2fe949).
  - Missing guidance (lore-bc7890): criterion 8 traces a main workflow back from its
    command to the guide. The user asked whether the sweep notices documentation that
    should exist. A list of unmentioned names was rejected: in hq it would have flagged
    a retired helper.
  - Authority (lore-e4b849): an authority path adds criterion 2 and removes nothing, at
    the root and under `docs/` alike. V9 said "criterion 2 alone", which passes already
    overrode, and gave a linked root authority path no 8–10 judgment.
  - Rulings (lore-7c1d5a): §5 gains a ruling note. Rulings and remarks written into
    resolution notes made obs reject those notes (ops-2fe949, fam-3f208e).
    obs-a8326c owns reading the new note; obs reports it as unrecognized until then.
  - Unread text (lore-60599b): unread ranges carry forward across reviews. Taken from
    the latest note alone, a replay on hq never reached 2,943 of 4,493 lines in eight
    passes. A section too long to fit is passed over, so it no longer blocks the
    documents after it. The same study (lore-5eafcc) compared a change-aware order and
    kept v9's.
  - Execution bounds (lore-a8fe3a): the review phase names the read-only Git and lookup
    commands §3 always required.

  Criterion numbers, the order references are read in and the 800-line budget are
  unchanged. Application probes cover the natural cases above and three synthetic projects. The
  natural cases are the ones that prompted the changes, so only the synthetic projects
  test them independently.
  A workflow missing from every guide was tested only on a synthetic project, and no
  rate or corpus-wide improvement is claimed.
