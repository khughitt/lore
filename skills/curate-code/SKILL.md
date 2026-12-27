---
name: curate-code
description: Use when asked for a project distillation pass, or to find deletion, simplification and consolidation opportunities in a fast-moving project's code and test architecture. Not for task-corpus curation or public-guide prose drift.
---

# Distillation review

Produce a small set of changes the owner can judge against the project's intent.
A small implementation is not sufficient evidence that its contract is unnecessary.
This is a read-only assessment, not permission to implement or file its proposals.

## Scope and inputs

Run `/curate-code [--project <prefix>]` for the named project or, by default,
the project that `tasks where` identifies in the current checkout.

Assign one run ID with `python3 -c 'import uuid; print(uuid.uuid4().hex)'`.
Keep it on the owning task with the request, filters, reviewer, snapshot
(`date -u +%Y-%m-%dT%H:%M:%SZ`) and original code and records revisions
(full IDs where available). Carry those inputs through interruptions and retries.

Use the tasks skill for the owning review task. Resolve the target prefix with
`tasks projects --json`: `<checkout>` is its code checkout and `<records>` is its
full project records directory, not merely `docs/specs`. Read `<checkout>/README.md`,
`AGENTS.md`, reference docs, and relevant goals and source records. Read both
`<records>/docs/specs/` and `<records>/docs/plans/`, plus task bodies and notes under
`<records>/tasks/` through the CLI. Follow references and human clarifications.
Record unavailable evidence as a gap; an empty code-local docs directory says
nothing about detached records. Keep implemented capability distinct from intended
scope and provisional limits.

Exclude dated-document migration (ops-9a11f4) and public-guide prose drift
(`bin/doc-review`, curate-docs); use those existing owners. Selection and recurring
cadence belong to the calling workflow, not this skill.

## Read-only pass

The controller may do the investigation itself or dispatch a researcher with these
instructions and the resolved roots. Researchers and critics must not edit code,
create files, run tasks writes, commit, start servers, or run broad test suites.
They return full findings in their final message. The controller alone maintains
the owning review record and saves the report in its authorized records destination.
No target-project proposals are filed before owner acceptance.

1. Pin the code revision and records basis; note dirty paths and scan limits.
   Rank current tracked code files, including tests, by **30-day non-task commits
   touching the file × current line count**. Use a fixed UTC cutoff, exclude merge
   commits and task-only bookkeeping, and state the exclusions and counting method.
   Exclude generated/vendor files; do not exclude tests merely because they are large.
   Show the top three products and assess each for internal responsibility coupling
   and a possible `simplify` change. Fewer than three eligible files: assess all.
2. Investigate deletion and consolidation candidates as well. For any caller or
   probe deletion, follow its dependency chain into `src/` (or the project's source
   roots), recursively distinguishing newly dead plumbing from shared live code.
   Record the checked chain and surviving consumers, not just the deleted entrypoint.
3. Complete the evidence card below for **every proposal and direction question**.
   Missing evidence means unverified, never a verified proposal. Put rejected
   candidates and their reasons under **Not proposed**.

## Evidence card: Chesterton's fence

| Required check | Evidence to record |
| --- | --- |
| Origin and purpose | `git log -S '<symbol or contract text>' -- <paths>` and the relevant introducing/changing diffs; search earlier history beyond the 30-day ranking window. |
| Accepted contracts | Relevant specs **and plans**, their approval/source records, request guards, parsers, test guards and semantics the replacement must preserve. Follow historical moved-document references. Search specs, plans and task bodies for each deleted symbol's exact name (fixture, helper, flag), not only for design text: a plan step may have created what the pass proposes to delete. |
| Task overlap and intent | `tasks search --project <prefix>` with explicit status coverage: `todo`, `doing`, `blocked`, `idea`, `shelved`, `done`, and `dropped`; follow moved records. Read matching tasks and notes; search does not search notes. Record search terms and results, including absent matches. |
| Caller completeness | Before removing an import/module, enumerate every occurrence in affected files and all callers across source, tests, scripts, configuration and exports. Check indirect/public consumers; a narrow grep or no internal caller alone does not prove dead code. Include consumers reached outside ordinary imports: other registered checkouts that put the target's directories on the import path (`sys.path` or `PYTHONPATH` injection, conftest path setup) and import its test helpers, and scripts retained as task attachments or under records. |
| Replacement safety | Explain how the proposed replacement preserves every applicable contract and plan-mandated guard. Green tests cannot justify replacing a real checker hook with a success stub. |
| Retirement | Separate code/test retirement from state/evidence inventory and disposition. Preserve “after nothing needs it” conditions; code retirement grants no evidence deletion. |
| Convergence | Establish an unmet requirement before suggesting subsystem convergence, including as a direction question. Different commit/recovery constraints may justify distinct systems. Similar code alone is insufficient. |
| Gain | Verify exact counts and distinguish lines, symbols, variants and match arms. State branch/trigger conditions for scans or repeated work. Label unmeasured performance benefit as a hypothesis; do not invent a speedup. |

For example, removing a fixture's `common` import requires listing **all** its
helper calls and checking the accepted test plan's real-checker hook requirement.
Replacing only the displayed helper while stubbing that hook is not a safe deletion.

## Controller verification and critic

The controller checks every candidate and question against original code, history,
records and accepted intent: spot-checking three counts/imports is insufficient.
Recompute quantitative claims, verify the top-three simplify assessments and
transitive dependency coverage, and resolve or withdraw unsupported remedies.
Record which claims were checked at which revisions and what changed.

Then dispatch **one independent read-only critic pass** against the frozen draft,
cited code and records revisions, and this protocol. The critic checks provenance,
caller exhaustiveness, required guards, retention conditions, convergence premises,
counts and scan conditions. It returns actionable findings with locations, severity,
reviewed revisions and reviewer identity (found only as the global instructions allow).
Preserve its full review using the applicable reviewer-report convention; a designated report write, where required
by project instructions, is its sole write exception.

If independent review is unavailable, stop short of owner handoff and record the
missing critic as the next agent action; never label a self-review independent.
Resolve critic findings against the evidence, recording dispositions before saving
or handing over the final report. Withdraw unresolved items; do not silently accept
a conflicting verdict. Existing project correction/re-review requirements still apply.

## Report and handoff

Check the owning task's authorized destinations first. Preserve existing paths
on edits. Keep typed rounds in `review record` attachments and other required
workspace reports at their unique workspace paths. Never duplicate either.
The controller saves a returned standalone critic review once, separately
from the final distillation review.

For standalone reviews require authorized private records. Keep specific
project destinations. Follow the installed tasks skill's `references.md`.
By default use
`docs/notes/<slug>-distillation-report.md` and a distinct `<slug>-critic-report.md`
there for the standalone critic. When the project's own guidance outside
generated regions says “Private working documents follow ops working-documents version 1.”
use these private records paths for new standalone reviews instead.

    docs/process/YYYY-MM-DD-review-<task-id>-<slug>-critic-report.md
    docs/process/YYYY-MM-DD-review-<task-id>-<slug>-distillation-report.md

Use each document's local creation day, the actual owner and unique safe slugs.
Avoid report, summary, findings and analysis as prefixes in any case. Before
writing, declare each separate path on the owner as a distinct output with
`kind=review`. In v1 put `Owner <task-id>` in the first paragraph below one H1.
Give reviewed revisions, reviewer identity, findings and verdict. Preserve
the full critic text and cite its authorized location from the final review.
Use portable paths labelled as code or records and include the verification
record. Commit records through `tasks commit` as the profile directs. Before
each v1 commit the committer follows the tasks skill's `commits.md`, runs the
ops checker, records command and result on the owner, stops on failure and
rechecks after edits.

The report contains, in order:

1. **Summary:** where complexity concentrates; scan window, exclusions and limits;
   the top-three ranking and a simplify assessment for each (including reasons to keep).
2. **3–5 verified proposals**, labelled `delete`, `simplify` or `consolidate`:
   **What**, **Evidence** (paths, symbols, commits, specs/plans and task checks),
   **Gain**, **Risk and cost** (`xs`/`s`/`m`/`l`), **Overlaps**.
3. **1–2 direction questions**, each with checked provenance, the unresolved owner
   choice, a recommendation and its trade-off. A question must pass the same gate.
4. **Not proposed:** rejected candidates and the evidence that ruled them out.
5. **Verification:** controller checks, critic verdict/findings and dispositions,
   with remaining uncertainty and revision-bound limits.

These are caps and useful target sizes, not quotas: report fewer when evidence
supports fewer, explaining the shortfall. Never pad with unsafe changes or invent
an owner decision. Publish the review evidence below and present the report
for owner acceptance even if publication fails. Only after acceptance
may the controller file the accepted items, checking overlap again then.

## Publish review evidence

Once controller checks, the independent critic, dispositions and final report
are complete, freeze one observed v1 `code.review` result. Report completion
at finalization in UTC whole seconds, independently of later owner decisions.
A parked review has no completion date. A terminal incomplete review is
`partial` with null completion and explicit gaps.

Resolve one registered ops root through `tasks resolve ops --json`. Require
`<ops>/bin/curation --version` to print `curation 1`. Follow its
`docs/curation-runs.md` producer contract and example, including first-use
backup and host checks. The controller alone publishes to the reviewed
project's authorized records. The recorder may create and close its reusable
log. Leave reviewed code untouched.

- Use the target prefix, original run inputs, skill revision as procedure
  and owning task ID. Link exact report, critic and disposition evidence
  by path and revision or digest. Keep foreign project details private.
- Count eligible, selected, judged, excluded and skipped **hotspots** where
  known (null otherwise). Record the scan window and ranking, examined paths
  and ranks in native coverage. Explain exclusions, sampling, evidence gaps
  and unexamined candidates in limits. Never imply project-wide coverage.
- Preserve verified proposals, withdrawals and questions as native verdicts.
  Count proposals and decisions separately. Changed and filed are zero.
- Keep the exact JSON in the authorized private handoff until confirmed.
  Run `<ops>/bin/curation record <result.json>` and verify the run ID with
  `<ops>/bin/curation last --project <prefix> --include-runs`. After a
  failure follow the contract's recovery steps and retry that input alone.
  Do not repeat the review or file anything on a publication retry.
- Include project, activity, run ID, scope, filters, completion, hotspots
  judged / selected / eligible, limits, action counts, evidence, log and
  attachment in the summary. Separate pending decisions and recording errors.

## Stop signs

| Temptation | Required response |
| --- | --- |
| “The reviewer says it is obvious.” | Complete the evidence cards and controller verification. |
| “We can send this tonight and verify later.” | Finish verification and the critic first; if blocked, report incomplete status. |
| “The specs directory is empty.” | Resolve and inspect the full records root, including plans and closed tasks. |
| “Tests pass, so this guard is redundant.” | Read the accepted guard contract and preserve its behavior. |

An incomplete pass is not an accepted report. Keep its missing checks explicit;
continue available agent work rather than handing the owner's decision back early.
