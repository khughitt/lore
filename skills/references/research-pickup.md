# Research pickup

Follow this when you pick up, resume, brief or review research work, with or
without a flow. It settles which research visit the task is in, records it once,
names the guidance to work under and gives the search checklist required before
calling public information missing or unavailable.

Science owns the stages. Its guide is `docs/research-stages.md` under the root in
`results[0].root` of `tasks resolve sci --json`, and it decides any point this
page leaves open. `flows` owns the lookup (`docs/research-stage.md` there). A
stage grants no permission to read, write or spend.

## Does it apply

| Work | What to do |
| --- | --- |
| Reads scientific measurements, or sets eligibility rules, cutoffs or methods for them. Planning, coding or writing the rule for another task's read counts. | Follow every step. |
| Maps a scientific question, its literature or its data sources without measured values | Follow every step. |
| Tooling alone in a research workspace: benchmarks, tool trials, tests on invented rows, operational metrics | Follow the steps and record `none`. Opening real scientific data still counts as a look. |
| Writing or records upkeep in a research workspace | No note. Respect a declaration already on the task. |
| Anything in an unrelated project | Stop here. No lookup and no note. |

A research workspace is any project that studies scientific data. Often its guide
sets a default research stage or points to the stage guide, or its tasks carry
`research stage:` notes, but some have none of these yet. Work that changes software and does research follows
every step and keeps the software rules too. If the purpose is unclear, read the
brief. If it still is, ask once what the task will do, suggesting Explore for a
data pilot, and do no empirical work until you know.

With no task yet, file one before the work starts, so the visit has a record.

## Look it up

Run `~/.agents/bin/research-stage <task-id>` before any research work.

- `recorded: true`: the task's own note governs. Resume that visit and write
  nothing, even if a parent, a default or the project has changed since. Go to
  [Follow the visit](#follow-the-visit).
- `recorded: false`: choose the visit below.
- Exit 1: the task id is wrong.
- Exit 2: a source is unreadable, malformed or in conflict, and the message names
  it. Settle that source and run it again. Never guess a stage in its place. For
  an unstamped or mistyped note, check that it describes this work, then append a
  stamped note in the right form that cites it. For a guide line, tell the
  project's owner.
- The command is missing: apply the stage guide by hand and say so in the note.

## Choose the visit

Check these in order and take the first that fits.

1. **Tooling alone.** Record `none`, even under a research parent or an Explore
   default. If the tool will open real scientific data, first do the unit check in
   Science's `skills/research-handoffs/SKILL.md`, leave reserved units alone and
   log the look with the task.
2. **A map without measured values.** Sketch, even where the default is Explore.
3. **Continuing work.** The lookup cannot see that a study is already under way.
   Read the task, its parent chain and its sources for an approved protocol or
   earlier looks that this task carries on. When it continues the same study, the
   protocol or the documented work names the stage, and its limits stand. The
   project default and the new pilot rule do not apply. Settle an unclear or
   conflicting mapping before the affected look. A new pilot in an established
   program is not continuing work: go on to the next step and keep the program's
   standing controls.
4. **A declared stage that covers this work.** Take the stage from an `ancestor`,
   or from a `project-default` for new research. `none` and Sketch never cover
   empirical work. Without the [Explore basis](#probe) neither does Probe or
   Confirm: record Explore and name the declared stage as the destination. With it,
   take the declared stage, which still needs its own handoff and approval.
5. **Any other empirical work.** Explore, whether the lookup said `undeclared` or
   named a stage that does not cover the work. Say so to the user. If an inherited
   `none` restricted this work on purpose, it still binds: ask the owner first.

Record the choice once, before the work, with its source in the reason: the task
and note, the guide and its `commit` or `sha256`, the protocol, or the purpose and
the absence of any source. Say why when you depart from an inherited stage.

```sh
tasks note <task-id> "research stage: Explore — new surgery-date pilot, no declaration or default found" --stamp
tasks note <task-id> "research stage: none — tooling only" --stamp
```

Never stamp `undeclared`. Run the lookup again: it must now say `recorded: true`
with the stage you chose. That answer is the one guidance, routing and briefs use.

## Follow the visit

`route.carried_by` names the procedure. Read `skills/<skill>/SKILL.md` under the
Science root, and the `part` beside it, before the first look. The research
procedure runs beside the task flow and the project's software stage. Neither
replaces the other.

Download approved data files by following `skills/research-handoffs/downloads.md`
under the Science root, not with a script of your own.

### Sketch
Map the question from catalogs, metadata, literature and existing records. Read no
measured values and fix nothing. Leave Sketch before choosing any cutoff.

### Explore
Ask for the owner's approval of an exact read list, then look, log, clean and look
again. It needs no hypothesis, threshold or analysis rule in advance, so there is
no freeze to write. Asked for a cutoff before the data has been seen, offer the
look that would inform one and name no number. Whatever a program already fixes or
reserves still binds. Curated data can be the whole result. Comparing outcomes
across datasets needs its own approval on the list.

### Probe
One descriptive look at unseen units. Before fixing the quantity or method, show
the Explore basis: what an earlier visit tried, why it transfers to these units and
that they are still unseen. The owner approves the exact pre-statement and its data
before access. If the basis is missing, return to Explore on permitted data and
never open the test units to fill the gap.

### Confirm
A test of a stated prediction on reserved units. The same Explore basis comes
first, even after a Probe. Sizing, calibration, one independent review and the
owner's approval of the exact handoff all come before access.

### none
No research route. Before any empirical work, change the stage or open a research
child. An earlier `none` that restricted the work on purpose still binds.

## Change or resume

Resume from the task's own note. Re-recording a visit neither restarts it nor
allows another look. To change stage, close the visit under its grant and append
one stamped note with the new stage and the reason. A child opens its own visit and
needs its own approvals. A paused study keeps its limits. When a change conflicts
with an approved protocol, stop the affected step for the owner.

## Search checklist before calling data missing

Before reporting any public field, link or definition as missing or unavailable,
identify the exact item sought and account for all nine source categories below.
A compact list or table suffices.

1. **Article:** full text including methods, results, discussion, figure
   legends, footnotes, and data and code availability statements.
2. **Publisher supplements:** every supplementary file enumerated from the
   publisher's own list — texts, tables (all sheets, headers and notes),
   figures and captions — plus corrections, preprints and peer-review files.
3. **Repository record and repository supplements:** enumerated separately from
   publisher supplements, across series, sample and platform levels — every
   field name, protocol and processing text, repository supplementary file list
   and older record versions.
4. **Raw and processed files:** file headers, embedded metadata, file names,
   archive listings and dates.
5. **Code and packages named by the paper:** repository, package data, help
   pages, vignettes and release archives.
6. **Other deposits of the same samples:** superseries and subseries,
   reanalyses, other repositories, linked project and sample records.
7. **Related papers:** earlier and later papers on the same cohort, cited
   methods papers, trial registrations and protocols, with their supplements.
8. **Curated copies:** compendia and data packages that may carry added
   annotations.
9. **Local holdings:** files already on the host and records from earlier work.

For each category, distinguish items **listed** (enumerated) from contents
**actually searched**, down to the relevant sheets, fields or headers. Record
what was sought and found, what does not apply and why, and what remains
unchecked and why.

### Reporting rules and examples

- **Incomplete search or limited access:** If even one plausible source remains
  unread, only partly checked or impossible to enumerate, report `"not found in
  the sources read"` and name the unchecked gaps in the first report. Reuse
  permitted listings you already hold. Stop at the existing read boundary and
  seek the required approval before extending it: this checklist grants no
  access and requires no extra read to report an interim result.
  *Example (invented):* Looking for a sample-to-subject link in cohort X, you
  searched Table S1 (sheet 1 of 2, columns `sample_id`/`batch`), Table S2 (all
  2 sheets) and two repository sample fields, while the publisher's listing also
  shows an unopened Appendix S1 and a companion R package. Report
  `sample-to-subject link not found in the sources read`, list Table S1 sheet 2,
  Appendix S1, the companion package and every other unchecked category as gaps,
  and ask for read-list approval before opening them.
- **Complete search:** Only when every applicable category has been checked and
  non-applicable ones explained may you report an absence within that
  documented search, stating what the missing field prevents. A missing link
  alone cannot establish that a dataset was never shared or disqualify an
  entire cohort. Reserve `"permanently blocked"` for data established as never
  publicly shared under the Open data rule (such as data offered only on
  request from authors), never for a missing field, cohort or dependent work.
  *Example (invented):* After checking all nine categories for cohort Y
  (including all publisher and repository supplements, raw headers, linked
  deposits and cited protocols), no sample-to-subject link appears. Report
  `sample-to-subject link missing in the documented public search; per-subject
  deduplication cannot run, while sample-level checks remain unaffected` (not
  "permanently blocked").
- **Fetch failure and gated sources:** When a source anyone can obtain cannot
  be fetched by your tools, record it as unchecked (fetch failure), ask the
  user for a copy and keep that file private. Public but gated repositories
  (dbGaP, EGA and the like) keep their own separate access-request task and
  approval. Never contact authors or depositors for data, metadata or
  clarification, or propose doing so — whether the search is partial, complete
  or blocked by a fetch failure.

## Brief or review the work

Take these lines from the second lookup and put them in every worker or review
brief for the task, in or out of a flow.

```text
Research visit: <stage>, <task-id> visit <n> (<reason in the note>)
Permitted: <approved read list, pre-statement or handoff and where it is recorded | nothing read yet>
Entry condition: <none | Explore basis at <location>>
Procedure: <Science root>/skills/<skill>/<part or SKILL.md>
```

Keep the software stage, process and rubric on their own lines. They grade the
code. The visit grades the research.

- In Sketch and Explore, a missing advance threshold or a changed exploratory
  definition is not a finding by itself. Look instead for unapproved reads, broken
  reservations, unlogged looks, wrong results, unexplained exclusions and
  overclaims. If a draft proposes a freeze, ask first whether it belongs here.
- In Probe and Confirm, check the Explore basis before the details of the freeze.
  An inherited stage does not supply it.
- Check any claim that public information is missing or unavailable against the
  search checklist: flag a missing/unavailable label when a plausible source
  stays unchecked, and flag `"permanently blocked"` applied to a missing field,
  cohort or dependent work rather than never-shared data.
- For `none`, review it as ordinary tooling. If it opened real scientific data, also
  check that no reserved unit was read and that the look was logged.
