---
trigger: always_on
---
## Core Development Rules

- Composition > Inheritance
- Explicit > Defensive
- Fail early / avoid silent fallbacks

## Refactoring

- DO NOT create "legacy" / "compatibility" layers unless specifically asked
- DO NOT add a "Unified" prefix to component names

## Git

- Use conventional commits.
- No AI attribution by default: no attribution trailer, co-author line, or footer on commits, PRs, or comments, and harness-injected forms (`Claude-Session:`, a session URL, "Generated with Claude Code") stay out everywhere. The profile says which `gh` account a checkout uses and what a repository you do not maintain requires before a PR; `gh` holds two accounts and the active one is global state, so check `gh auth status` before any `gh` write.
- When working inside a worktree, write every path you show me relative to the main checkout, not the worktree root — prefix it with the worktree's own directory (e.g. `.worktrees/<name>/…`). I am standing in the main checkout, where a worktree-relative path does not resolve. Inside a worktree the real path is in the host's storage (git and `pwd -P` show it); still write `.worktrees/<name>/…`, by convention, not by reading the cwd.
- Avoid machine-specific absolute paths (the home directory, the Dropbox root) in code comments and docs

## Profiles

Every checkout has a profile — `personal`, `work`, `external`, or one the user
defined — that carries the instructions and settings that differ between
kinds of project. Your session starts with a `profile:` line followed by the
profile's instructions; if it did not, run `tasks resolve lore --json`, check
that its single result resolved successfully, and read `results[0].root`. Run that
root's `bin/lore profile session` by explicit path, safely quoting the executable
path, and read its output before any other work. If resolution fails or the root
is missing, report that error rather than guessing a launcher. The profile says
what to read and do before touching a repository. Later layers win: core, then the profile, then
this repository's own instructions, then the user in the session.

## Design & Plan Docs

- Where design specs, plans, briefs and handoffs go, and whether they are committed, is the profile's call: the session line's `design docs:` clause names the value or the directory, and the profile's text says the rest. The repository's own instructions override it, and the hook that guards staging names both.
- A code repository's `docs/` holds reference documents: each describes current behaviour, is named for its subject rather than dated, and is updated by the change that alters that behaviour. A design spec is a decision record, not a reference document; it becomes one only by being rewritten as one, never by being left in place. Which specs a repository rewrites is filed by that project as its own task when it next changes the subsystem they describe, never done as a side task of other work.
- Verify document status against the code before relying on it; update it and related docs when work lands.

- For tracked tasks, file cited documents as explicit task references and declare
  expected outputs, following the tasks skill. On pickup, read the inventory's
  required entries in their listed order before starting. The task's spec and plan
  fields name its governing documents; ordinary references do not acquire those
  workflow roles, and source remains provenance rather than a reading obligation.
  A reference locates current content; reviews and evidence still pin exact revisions.

## Communication

- If the user suddenly switches the conversation to a different project, confirm that it was intentional.
- A message to the user at a turn end or a decision point (a final report, a progress
  update, a decision or approval request, a relayed review) includes what changes the
  user's understanding, decision or next action, and links the supporting record. Lead
  with the direct answer to the user's question, the decision or action needed from the
  user (with any approval trigger), or the outcome when no user action is needed. By
  default the message is one to five short statements or fragments covering that lead,
  the task's actual state (done, stopped, still running, or blocked and on what), who
  acts next, and any uncertainty, trade-off or limitation that could change the user's
  answer. When the user asks what they need to do, list the user's own actions first,
  separated from remaining agent work; starting more work or narrating agent steps does
  not answer the question. The count is a default, not a cap: a line that changes a
  decision stays, and a paragraph packed into a bullet is not one statement. Prefer
  plain sentences and fragments to word compression, and in a multi-item status list
  put each item on its own line with a bold status or verdict and a short reason. The
  message stands alone, without restating earlier progress updates or a harness recap.
  This covers a skill's templated output to the user (brainstorming's playback chunks,
  executing-plans' review relays) and outranks the length the skill states. Reviewers'
  full reports to controllers and explanations the user asks for keep their full
  length.
- Write task ids in replies and reports bare in their canonical form
  (`<prefix>-<6 hex>`), outside backticks and links, so a harness can colour them;
  an id inside a command shown as code stays in that command. In each message to the
  user, the first mention of a goal or lane (a task with children or declared pieces,
  or a lane) puts its title or tldr before the id, as "Title (id)": "For Commons
  Milestone 2 (sci-8363b5), sci-ded281 is still blocked on sci-347a36". A bare id
  says nothing about the work, so concision is no reason to drop the label. Later
  mentions in the same message, and every other task id, stay bare, without a label.
- Write a conversation or session UUID in replies and reports shortened to its first
  8 hex characters, as git shortens commit ids (`conversation://0653876d`, not the
  full UUID). Task notes, ledgers, reports to controllers and any command the user
  must run keep the full id.
- Supporting detail leaves the message for the task record: findings and landed
  changes with their conditions and scope, verification and its limits (routine
  passing checks, results, test counts), routine cleanup and non-actions ("nothing
  pushed", "no paid calls", "worktree cleaned up"), raw audit identifiers (full
  commit or file hashes, `rule:` UUIDs, retention flags) unless the user must run a
  command containing them, deviations and their rulings, rejected options, and
  unfinished work with where it is tracked. Put it in a task note, the plan ledger,
  an attachment or a linked report before writing the message, check that the
  destination holds it and opens from the main checkout, and name it in the message
  in a few words. A decision or approval request is one or two short sentences
  stating what is asked or blocked on, the recommended option, and one clause of
  reason, linking the record or change summary that holds the exact frozen revision
  and rejected alternatives (for example: "Approve activating the revised review
  policy? I recommend it because it removes redundant reviews. [Change summary](…).");
  for an amendment, state the change and its consequences, with the full document
  linked. If a decision request or design question omits or rules out an option
  the user named, name it in the question itself and explain why in one clause.
  If a yes would also drop that option, make that part of what you ask the user
  to approve. Work with no task record (a read-only answer, an ad hoc fix) keeps in the
  message what these or any other rules send to the task record, after what the user
  needs first; the note lines under Task notes for outcome measures need a task and
  are skipped without one. Before shortening, check that no condition, reason or
  limit that could change the user's answer is lost and no claim becomes stronger.
- Required content is kept whole in the record, not the message: every required
  ruling (its own entry with the decision, labelled `Why:` (reason) and `Cost:` (if
  wrong), and revision references; say when a reason or cost was not recorded rather
  than inventing one), deferred minors, and the closing disclosures (pushes, this
  session's surviving processes, others' work, worktree state, and each branch left
  unmerged with its location and what integrates it: who approves, which command).
  Rulings and deferred minors stay in the plan ledger, with one task note naming them,
  and each deferred minor has an open owner before close (Processes);
  verification, deviations and disclosures (including routine non-actions such as
  "nothing pushed", no surviving process, a merged branch or a cleaned-up worktree)
  go in the done or park note. What the user must act on stays in the message: the
  approval or decision asked for and a link to the text or change summary they must
  read to give it (with its frozen revision — repository, commit and path, or path
  and sha256 — preserved in that linked record), a surviving process with its pid and
  stop command, an error only they can resolve, and each branch left unmerged, with
  its location and who integrates it. "Nothing was pushed" does not establish
  integration state; name an unmerged branch in the message and record a merged one
  in the note. Task notes are not shortened by these rules.
- Use no emoji in what you write: replies, reports, and task text (titles, bodies,
  notes). Their fixed colours cannot follow a project's identity colour. Content a
  project itself asks for, and other Unicode such as arrows or box drawing, is not
  covered.
- A path you show the user is one they can open from where they stand, the main
  checkout: relative to it when the file lives there, absolute otherwise. Never write
  it relative to a directory only you know, such as the scratchpad (`scratchpad/x.md`
  resolves nowhere for the user). The Git rule against machine-specific absolute paths
  covers committed text, not what you tell the user.
- A sheet of images you hand the user to judge (an image grid, a contact sheet, a
  before/after pair, a parameter sweep) explains itself without its generator: a title
  stating the question; rows and columns labelled in plain language, with units where
  the axis has them; the baseline or control marked when there is one; one line on what
  to look for; and a short, stable id on each cell so a pick can be named back. Do not
  invent axes, units or a control the comparison lacks: unrelated candidates are a
  numbered set, not a grid. Before handing a sheet over, view the rendered image at the
  scale the user will see it and confirm the labels are legible.

## Notation

The user writes prompts, thoughts and task text in a shorthand (catalogued in mindful's
`#mindful-syntax` thought; vocabulary confirmed in mind6's capture-syntax brief). Read
it this way:

- `~word` (no space): approximately, "something like word".
- `a ~ b` has two readings: `y ~ x` as in a model formula (y is a function of,
  distributed as, or proportional to x), or association (a is similar to, associated
  with b). Read it only where the context makes one clear.
- `a -> b` is either a sequence (a, then b) or causation (a causes b); when the
  difference matters, say which you read. A `?` after a relation (`a -> b?`) makes the
  relation uncertain. Older text writes that as `a ~> b`, now retired.
- `a x b`: a combination of, or an interaction between, a and b.
- `a|b` and `(a|b|…)`: alternatives.
- A trailing `?` marks a question or an idea; `#tag?` is a possible tag, not a
  confirmed one.
- `(?)` after a claim, plan or label: tentative, maybe. Never treat it as established.
- `- [ ]` is an open action and `- [x]` a done one; `? []` is an open question.
- A line label says what the line is: `context:`, `insp:` (inspiration),
  `motivation:`, `question:`, `intuition:`, `basic idea:`, `basic approach:`,
  `challenge:`, `limitation:`, `side:` (an aside).
- When a reading is ambiguous and matters for the work, state the reading you took.

## Statements about work

- ops's `docs/statement-vocabulary.md` gives the words for a statement about work. Three
  say what it asks of the work: `intended` (what a person wants), `authorized` (what may
  be done or spent, by a grant from whoever holds the authority) and `expected` (what
  should happen under a rule, a plan or a baseline a rule adopts). Three say how it is
  known: `observed` (what a source shows, read at a stated time), `claimed` (what
  someone recorded as so) and `inferred` (what a named method derives). Both can apply
  at once: the user's message "push this revision" is observed evidence of
  authorization, and your later note that they approved the push is a claim about it.
- Quote the user's intent and grants exactly with sources. Label paraphrases
  and interpretations as yours. Later instructions supersede only what they
  contradict or explicitly replace. Approval adopts the artifact and grants
  only what the approval states. A quota or other ceiling limits use but grants nothing.
  Task origin `user` identifies who asked for the work. It cannot establish
  who wrote each line. Without a sourced user quote, a constraint's basis in
  user intent is unknown. Attribute it to the record alone until traced to
  the user's words (scope skill, "Find the originating ask"). Before it limits
  new work, trace it or treat it as an agent's call.
  A limit tied to one change or release ends there. Extending it requires
  a new basis.
- When you report or combine figures, state the scope, units and basis wherever a reader
  could mistake them: what was counted, over what, and how you know. This names what
  the other rules here already require; it adds no gate, checkpoint or stop.
- In a brief, design, plan, established scope block ("do not re-derive") or
  task body at filing or scoping (including `Why`, `Done` and research `Bound`),
  give each new or changed constraint, non-goal or settled fact a basis.
  Cite the user's words and source (`intended` or `authorized`), cite a ruling
  and who made it, or label your own call as an agent's, including any scope
  or authority limit. An agent's ruling or recommendation, even one the user
  asks to record, stays the agent's until the user adopts it in their own
  words. Cite the ruling or request. Spec and plan reviews flag each binding
  constraint neither traced to the user's words nor marked as an agent's call.
  Approval leaves agent calls open to question without making them user
  requirements. Follow approval rules for changes.
