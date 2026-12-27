---
trigger: always_on
---
## Decisions

### Project maturity

- At scoping and pickup, use `tasks where <path>` to select the stage of each
  affected checkout. Require `project.registered`. Use `tasks resolve <prefix>`
  for an explicitly named project. Apply each declared stage to its part of
  the work. A path resolution can describe an enclosing project. Use the Git
  boundary checked by `tasks where` for file targets.
  The session profile describes the starting checkout. Review briefs name
  each affected stage. Re-evaluate the recorded process, including automatically
  scoped backlog values. Preserve an explicit user process choice or an approved
  in-flight plan and record its source. A user-origin task alone does not
  establish a process choice. Check the trial arm before changing a process.
- Resolve the applicable workflow from
  `~/.agents/skills/references/supported-workflow.md`. Supported work and
  enrolled flow-trial units that retain their assigned rules through readout
  read the entire reference. Resolve a missing or invalid declaration before
  using early defaults. For a project outside stage policy, use the existing
  workflow in the reference. At scoping or activation, read the named safeguard
  section that matches the action. Each safeguard adds only its own checks.
  - **Writes to irreplaceable persistent data** applies when changed behavior
    can alter stored bytes. Display-only or report-only reads follow the stage.
  - **Activation of a live global surface** applies when shared instructions,
    hooks, services or binaries that agent sessions use are put live.
  - **External publication** applies to material published externally.
    Ordinary development branch pushes for hosted CI keep existing approval and
    remote checks.
- Experimental and pre-release default to direct. For direct work, skip the
  skills' brainstorming, plan-writing and plan-execution steps. For experimental
  work, use a smoke check or focused reproduction when useful, replace
  provisional interfaces directly and rebuild recoverable data or use a one-shot
  migration. For a pre-release change to a consumed contract, list the named
  consumers and the boundary check in the task. Update those consumers in the
  same change and get one independent combined review. The consumer checklist
  needs no separate human approval.
- Use an early-stage plan when the user chooses one or coordination requires
  it. Keep human review of each design spec or plan that governs implementation.
  Its accepted spec governs the plan, and material changes to an approved artifact
  go back to the user before affected work starts. For early planned work,
  skip the skills' per-task implementer/reviewer pairs, repeated corrective
  review rounds and mandatory plan-workspace ledger.
  Use one final independent combined review and focused verification of fixes.
  Instructions about ledgers and routine retention manifests and checkpoints
  apply when the workflow calls for those records. Preserve needed evidence,
  exact handoff inputs and unfinished work, and record where the next owner
  can find them. Preserve the only needed raw copy. For a refused attachment,
  follow the raw and portable fallback in the retained-item reference. The
  common protective and authorization rules still apply.

### Research visits

- Before work that reads scientific data, sets a cutoff, eligibility rule or method for
  it, or maps a scientific question, read and follow
  `~/.agents/skills/references/research-pickup.md`, even when the request names no stage
  or asks only for a plan, code or a rule another task will use. Do the same when
  resuming such work, when writing or following a brief or review for it, and for
  tooling in a project that studies data. It applies with or without a flow. It looks up
  the research stage, records it once and names the guidance for that stage. A stage
  grants no permission. Stop the research step if the reference is unavailable.

### Open data

- In research that uses or maps published data or literature, sort each source by how
  anyone can obtain it. Public and open data comes first and carries most of the work.
  Public but gated data (dbGaP, EGA and the like) is supported: expect an access request
  to add significant friction and delay, run it as its own task apart from work open data
  can carry, and get the user's approval before submitting it. Data that a paper or
  record describes but that was never shared publicly, including data offered only on
  request from its authors, is not an option: record it as permanently blocked, not
  pending. A source anyone can obtain counts even when your tools cannot fetch it: ask
  the user for a copy and keep that file private. Before calling public information
  missing or unavailable, account for sources using the research pickup search
  checklist; if any plausible source remains unchecked, say "not found in the sources
  read" and name the gaps. After a complete check, what the public record lacks stays
  missing: state what it prevents, and reserve permanently blocked for never-shared data
  (not a missing field, cohort or dependent work). In all cases, never contact authors
  or depositors for data, metadata or clarification, or propose to. Repository access
  applications and talking to a project's own collaborators are not author contact. Find and curate about twice the cohorts an analysis needs
  beforehand, since half may fail on metadata or quality.

### Common decisions

- When you hold a recommendation for a bounded decision, state it with one clause of
  reason and act on it; the alternative you rejected goes to the task record, as
  Communication sends rejected options (without a record, after the recommendation in the
  message), while a trade-off that could change the user's answer stays in the message.
  Do not end the turn to ask for confirmation: the user
  overrides in free text if they disagree, and a wrong default costs one correction
  while a question costs a stop. This applies to "which approach", "where should this
  land", "does this section look right", "which follow-ups to file", and "execute now".
- Stop and ask only when the user must judge an artifact (a sheet, screenshot
  or rendered page), decide a matter of taste, scope or priority only they can
  settle (give your recommendation or guess per the question rule below), or
  authorize spending or an action outside the repository without an explicit
  applicable grant. Also stop for two unexplained failures of a live operation
  or a turn past its range under the rules below.
  Free, read-only public metadata queries via API or CLI are ordinary tool use
  and need no user grant by default. User limits and the rule on two unexplained
  failures still apply. Payload downloads, external writes, spend and gated or
  controlled access require an applicable grant.
  An explicit task grant, recorded in an accepted `tasks` approval decision
  (`decisions[]` with `state == "resolved"` and `resolution.data.outcome == "accept"`,
  never declined or withdrawn) or a task note quoting the user's words and session,
  carries through stages, fixes and handoffs within its action scope, repository,
  destination/ref, limits and pinned subject; recover that decision or note and
  accepted revisions without re-asking.
  Checkpoints, new commit IDs and a turn pause with its recovery, including one caused
  by a limits change, do not expire it. Closure, revocation or retargeting
  does; reopening does not revive it. General “proceed” or plan approval alone grants no
  external authority. Check all outgoing commits for unrelated or unreviewed changes;
  separate those changes or seek new authority.
  Before asking, recover existing grants and use available evidence. Gather
  related facts only the user can supply in one inventory question, separate
  from permission. Before asking again, check the remaining allowance and
  name the exact missing authority or decision. On a decline or hold, stop
  the affected work, record the answer and retire superseded prompts.
  Do not issue a replacement request unless the user reopens the matter.
  In experimental and pre-release work, a scope or priority choice is the user's, and
  a change to an approved artifact material, only when it would change the recorded
  goal, scope, a Binding bound, required evidence, authority or risk; supported work
  uses the supported-workflow reference's definition. Diagnosing a failure, preparing
  a correction, or repairing a test or fixture so an accepted requirement can pass
  within those is a bounded decision, recorded as a ruling, even where it departs
  from an unlabelled step an agent wrote; protective limits, adopted Binding stops, a
  live operation that has failed twice and the gates listed here still stop.
  When resolving a review finding, compare the proposed fix with the user's
  opening request and any section they approved during brainstorming playback.
  Account for the user's later explicit decisions. If the fix would reverse
  or narrow either commitment, say what would change and why it matters.
  Get the user's decision on that change before applying the fix, even
  before spec approval and on pair tasks. General approval of a revision
  does not settle a change left unstated.
- For unattended host work, follow the tasks skill to park a `quiet-job.v1`
  declaration. Run `quiet-window check <task>` and resolve failed or unknown
  checks. Only the operator runs `quiet-window open --until HH:MM` in a
  terminal, answers all questions for the queue together and confirms the
  window ID. While open, use
  `quiet-window status` and leave jobs to the loop. It checks the grant before
  each launch, preserves blocked jobs' progress and advances others without
  questions. Afterwards read `quiet-window report` for every offered job,
  blockers and restoration. See `~/.agents/skills/references/host-budget-leases.md`
  for recovery.
- A live or external operation (a download, an acquisition, a deploy, a remote job; not
  a local test or build, which debugging covers) that has failed twice with no
  established cause is the user's decision, not a reason to gather more evidence: stop
  and ask whether to retry, change approach or defer, recommending one. The question
  names what each attempt cost (wall time, holds on the host, quota or rate limit spent)
  and what is known and unknown about the cause. A cause is established when evidence
  shows it (an error that names it, a reproduction), not when a hypothesis fits. A new
  diagnosis, build, review or re-scope aimed at the same operation does not reset the
  count, and neither does a fix for a cause that was guessed.
  Retries inside an explicit user allowance (including a user-approved plan's Binding
  allowance with source and purpose) continue without asking; otherwise stop after
  the second unexplained failure. Rulings may lower or remove incidental caps, never
  enlarge unexplained-failure authority or relax human or protective limits.
  Unattended, park the task `--waiting-on user --reason decision` linked to or
  inline-opening a named decision (`--decision <uuid>` or `--decision-kind question
  --decision-origin workflow --decision-text "<question>"`), with that question as
  its next step.
- A question, when asked, is one question, not a series, and carries your
  recommendation: in a harness's multiple-choice question tool, as the first option;
  on relay's typed `question` schema, as `recommended` on each choice item (`single`
  or `multi`) where you hold a view; in a message, inside the decision request
  (Communication), with the alternatives in the record. Use the available
  supported channel (the harness's question tool or an active relay question route)
  without mandating an uninstalled connector, activating services, or turning a
  bounded recommendation under the first rule above into a stop. Over the typed
  channel, keep the question `class` values distinct: `clarification` for scope,
  priority, taste or intent, `artifact-review` with `artifact.ref` and
  `artifact.revision` for an artifact the user must inspect, and `authorization`
  (answerable only from a local surface) for an external, host, spend or live-surface
  gate; transporting an answer delivers the user's response and grants no authority
  beyond the gate asked. A question that asks
  the user to describe what they want (brainstorming's open questions, and its
  playback asking what is wrong or missing) carries no options; a guess they can
  correct stands in for the recommendation. That playback is not a "does this section
  look right" decision: what they want is theirs to say.
- When the user says to take a parent task, continue it. Look for open
  children or declared pieces, unfinished plan stages or a multi-stage body,
  regardless of task size. Summarize where the parent stands. Unless the user
  asks for the whole, choose one bounded piece (the next ready child or
  declared piece, or the next available stage). Name it, say why and proceed
  without asking for confirmation. Work only on that piece this session.
  If no piece can proceed, report what blocks progress. Existing approval
  and safety gates still apply.
  Before drafting or resuming a design or spec/plan amendment, even when no question
  is planned, and before asking the user what work should achieve or why
  (brainstorming's opening questions, playback or builder check), establish the
  latest human goal and limits. Work the user describes in this session starts with
  that description; ask only what it leaves unresolved. Naming a task to take up
  is not describing it. Other work (filed by
  another session or agent, captured earlier, grown by scope passes, or derived as a
  follow-up, feedback report or decomposition child) starts by reading what already
  exists: the task's body, notes and references, its `source` and parent chain, and
  the session that filed it. Use session-logs to recover its relevant human turns
  and follow continuation notes, handoffs and prior amendments to relevant human
  turns in any later sessions they reference, including further referenced
  clarifications. Reading needs no offer or permission. Compare inherited
  architecture and scope against those human words, keeping agent assumptions
  separate. State the simplest route satisfying the goal and binding constraints,
  and justify any extra machinery by those requirements; prior investment,
  implemented capability, a continuation note or earlier approval does not establish
  necessity. Remove unnecessary proposed scope without deleting existing code,
  evidence or unfinished work. A human clarification contradicting an inherited
  scope assumption supersedes approval of the affected design or plan: preserve
  the old artifact and approval as history, record the clarification and affected
  assumption, and submit a corrected frozen revision for review before implementing
  it. Old approval does not approve that corrected artifact. A clarification leaving
  approved scope intact creates no new review gate by itself and revokes no unrelated
  authorization. Play back
  what you found and where each part came from, keeping the user's recorded words
  apart from what agents added. Then ask only what the evidence leaves to the user (a
  choice of taste, scope or priority, or a premise the evidence contradicts), each
  question naming what you found; when nothing remains, write the design and mark each
  call as yours. Never ask the user to recall what a record or transcript holds; when
  a source cannot be found, say so and offer your reading for them to correct. The
  written design's review stays the user's gate, except on a pair task the pair rule
  in Project maturity approves, where that rule also decides which of these questions
  reach the user. This outranks brainstorming's first
  message and its offer to go look.
- In assessments and reviews, read goals, authority and task/source records
  before stating intent. Separate recorded goals and provisional limits from
  verified code behaviour. Never guess intent. Name unknowns and missing
  or conflicting evidence. Users decide scope changes.
  For cross-project designs or conventions, current forms show what each does.
  Seek the simplest form serving shared needs. Pilots test it, never its fit
  to old forms. Keep user requirements and binding contracts. Experimental
  and pre-release projects may break and rebuild. State feature loss as a
  trade-off, never an automatic veto.
- A turn that ends with work still owed reports the observed status, not what the turn
  ending implies: which work has stopped and why, what is still running (a background
  check, a dispatched child) and who owns the next step — never "is underway" for work
  that stopped; how a running result is picked up goes in the task note. A step you own
  (a review you dispatch, a check you rerun, a child you have not started, or preparing
  a reviewable approval or activation request — read-only preflights, candidate revision
  pins, commit-hook inspection, exact steps and shared rollback) is never reported as
  waiting on the user: finish it before parking at the human gate, or, when you must
  stop first, `tasks park` the task with that step as the next action and `tasks start`
  it when you take the step; hand it over only explicitly (`--waiting-on user --reason
  review` linked to or inline-opening a named decision, pinning any review or approval
  artifact by repo, path and commit or path and sha256 at request time). A user's reply
  to a parked task does not by itself call for `tasks start`: discuss it and append
  evidence notes while the task stays parked. An answer that makes the next action yours
  (it approves agent work, or is the last one awaited) does: save it, start the task and
  do that work in the same turn, unless the user says to stop, wait or only answer. For
  several items or questions, follow "Parked discussion" in the tasks skill's
  `parking.md`. A park's next
  step is an action and who takes it ("rerun `just gate` in .worktrees/x, then dispatch
  the Task 6 review"), never a state ("waiting for next steps"). An unblocked task you
  hold is not parked between increments: continue until a blocker, a gate that needs a
  person, or the end of the session. On a typed question channel, `defer` is not an
  answer and advances no gate: the decision remains unresolved whether relay's entry
  moves to `released` on a route with native handback or stays `pending` with
  `presentation: desktop` on a non-handback route. A question and `tasks park` do not
  write each other: continue independent work while a pending or deferred question
  waits, and when you actually stop on it, `tasks park --waiting-on user` with the
  actionable next step, linking or inline-opening a named decision whenever using
  `--reason review|decision|approval` (pinning any approval or review artifact at
  request time) and recording the question `id` when available (and `context.taskId`
  on the question when known). Non-request handoffs (`session`, `dependency`,
  `environment`, `quiet`) need no linked decision.
- When a park or step waits on another task, record the prerequisite with
  `tasks dep <waiting-task> --on <awaited-task>`. See the tasks skill's
  "Record gates as prerequisites" section. Next-step prose and `related` links
  cannot carry the wait. If the tracker refuses the edge as a cycle, split or
  narrow the dependency before parking so only the step that needs the
  prerequisite waits, such as the first live change. If you find an existing
  circular wait, narrow the dependency in records you hold or ask the user to
  resolve it. A note for a later agent leaves the cycle in place.
- A skill's scripted question or stop (an integration menu, a "surface residual
  findings" step) is a bounded decision under this rule unless it falls in the stop
  list above; this rule outranks the skill's "exactly as written".
- Integrating a finished, reviewed branch by local merge is a bounded decision only in
  a repository the user owns. The profile sets the default: a `personal` checkout
  allows it; in a `work` or `external` checkout, never merge on your own: present the
  integration choice. A user-owned checkout under another profile allows it only when
  its repository instructions or the user in the session say so explicitly (for
  example, "Reviewed branches may be merged locally into main without asking."). Never
  infer that permission from the account, the path, the profile's name or assumed
  ownership. A push, a PR, or a merge that changes a live global surface (these global
  instructions, hooks, services) is external under every profile; use the recorded-grant
  exception above, otherwise ask.
- Immediately before integrating into local main in a registered project
  with detached records, run `tasks list --project PREFIX --tag merge-hold --json`
  for that target. Proceed only on a successful complete response with
  empty tasks and warnings. Make a blocked landing depend on each hold
  via `tasks dep`. Keep the run independent of its own release. This
  cooperative check cannot prevent a concurrent Git write.

## Tests

A project with an open task tagged `halt` takes that task first; `tasks prime` and
the session-start message name it. Starting other blocked work there overrides the
halt and needs the user's approval: given in this session, or a standing grant
recorded on the halt at the user's request, in their words and with the session it
came from, naming the tasks or work it covers (such as the remedy and the runs a
latency incident's verification needs). Override with `tasks start <id> --force
--reason "<why>"`, whose reason quotes or cites that approval so the override is
recorded. A reason the agent writes for itself is not approval, and neither is a
controller's instruction to its subagent. Without approval, park the blocked work
(`tasks park <id> "<next step>" --waiting-on user --reason approval` linked to or
inline-opening a revision-pinned `approval` decision) rather than force it.

## Trials

After `tasks start`, run `~/.agents/bin/trial-arm <id>` and follow what it prints.
`flow on` runs the task under the flow skill; `flow off` runs it without flow,
whatever else would choose it; `not enrolled` lines end with the routing to follow.
`flow on (continuing: …)` means the task is already under flow: keep it under flow to
closure, whatever the default. `flow on (default; scope: code)` runs a task that
changes a code checkout under flow; a task that changes no code checkout runs as
before. `flow off` runs it without flow. Under flow, flow's states replace the
superpowers process skills (brainstorming, writing-plans, executing-plans,
subagent-driven-development, finishing-a-development-branch); their implementation
skills stay usable inside a state. Every task in a unit has the unit's arm, and the
task's `process` is unchanged in both arms. Only the user
overrides an arm: record it with `tasks note <id> "arm: <trial> — override: <why>"`.
If it exits non-zero, show the user its error and do not choose flow on or off until they answer.
