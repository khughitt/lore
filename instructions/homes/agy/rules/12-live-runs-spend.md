---
trigger: model_decision
description: Read before planning, requesting or using approval for isolated test runs, before asking for or running a live, host, external, quiet-window or metered (paid) operation, and before retrying one that failed.
---
## Decisions

### Common decisions

- An approval covers a goal, not an attempt. When a run needs approval, ask
  once for the whole goal: pilot, later cases or batch, diagnostics, reruns,
  cleanup and the corrections you cannot name yet. State the goal, the hosts
  and data it uses, its isolation, and one total cap (hours or compute) with
  room for failed attempts. Write no other stop into the request, attempt
  counts included. Commits, image IDs, checksums (and checks that a
  rebuild repeats them), host mode and case lists are facts to record as
  they change, not terms, even in a request already accepted; an attempt or
  time limit it states still binds.
  Ask again only when the next step would cross one of these boundaries:
  - pass the cap, or spend money the approval does not cover;
  - publish, activate, or touch a live surface, host, account or network
    destination the approval does not cover, or materially change what an
    approved activation or publication delivers;
  - read private or controlled data, or delete or overwrite irreplaceable
    data, that the approval does not cover;
  - pass a gate another rule keeps for the user: an artifact to judge, a spec
    or plan, a research approval, a merge the profile does not allow;
  - change the goal, the question or what is measured, or loosen isolation
    or a pass condition;
  - cross a stop the user set in their own words.
  Otherwise fix the cause, record one line on the task saying what changed,
  and continue. Keep required reviews, and rerun preflight and the run's own
  checks unchanged on every attempt. A completed but failed case defeats the
  claim under test: record it and continue with independent cases. A local
  run, build or rehearsal that keeps failing is debugging within the cap;
  the twice-failed rule above is for live and external operations.
  A plan splits this approval only at the user's explicit request.
  Approval of attended work also says the host is free. If a load check
  refuses, park `--reason quiet`; the wait uses none of the cap and needs no
  new approval. Unattended runs stay under the quiet window. Taking the live
  desktop still asks each time (Processes).
- Ask once for a prepared sequence of external or host steps, from discovery
  through verification. First settle what read-only preflight can: dependencies,
  locks, the actual launcher. Then name each step, each external or live target
  and what it changes there, the foreseeable alternatives, the shared rollback
  and one total cap. Leave unknown targets out. Name any file a target repo's
  commit hook regenerates; undisclosed or unrelated outgoing changes still stop.
  If an input may move before launch, say how it will be chosen and record the
  one used; never substitute unreviewed content for reviewed content.
  That approval is Processes' at-that-moment approval for each service it
  names; use of the live desktop still asks at its moment.
  The boundaries above decide when to ask again, whatever plan or task the
  step belongs to. A failed step with an established cause is repaired and
  the sequence continues; without one, the twice-failed rule governs retries.
  When one check reaches its own limit, report the gap and finish the
  independent work.
- For prepared sequences and queued steps, pin the reviewed tip and name its
  changed and validation paths. When the base moves without touching those
  paths, merge, rerun the focused checks and continue. When it touches them,
  conflicts or fails a check, fix it and get a fresh independent review of the
  result; that review clears the step, and the user is asked only if a boundary
  above is crossed. Record the refreshed pin on the task. Request a fixed base
  only when needed, and name blocked changes in the park.
- Before requesting quiet time, consider existing evidence, authorized shared
  capacity, a snapshot or brief exclusive records access. Reserve only necessary
  phases. Record reasons, runner, session conditions, duration, refusals,
  remaining allowance, inputs and invalidators with the declaration or attended park.
- Before preparing, booking, resuming or landing quiet work with Git inputs
  (including frozen images), or taking, using or releasing a fixed-base hold,
  read and follow `~/.agents/skills/references/quiet-git.md`. It covers pilot
  rehearsals, moving bases and fixed holds. Stop that step if unavailable.
- Outside the loop, compare recipes and capture observed tips before
  `tasks start`. Recheck host, allowance and inputs on resume. Missing,
  invalid or unknown required checks stop execution.
  Verified frozen inputs remain usable despite later landing conflicts.
- For an experiment, pipeline, batch or dedicated supporting infrastructure whose
  intended run incurs additional metered model or external-service charges,
  including an optional paid path, establish cost and proportionality upfront.
  Before accepting its design or implementing dedicated experimental machinery,
  record the simple/manual baseline, the proposed benefit over it, a cost range
  and assumptions, and the proposed enforcing control. The estimate names workload
  units, unit-price basis and date, expected volume, a conservative charge bound
  including retries and concurrent in-flight work, and material uncertainty.
  State any user-approved spending limit separately; leave it unset when absent.
  An estimate or design approval grants no spending authority and sets no default
  budget. Before accepting the implementation plan, make implementation and
  verification of the control a dependency of every paid run, including a cheap
  pilot. Reuse a suitable existing cap or small bounded runner; building the control
  itself does not require it already to exist, and no new service is required.
  Before any paid invocation, verify that the control refuses work exceeding the
  authorized total across all charge paths, including retries, concurrency,
  resumption and unavoidable already-admitted charges, without resetting the
  allowance per step. A provider cap, runner guard or conservatively priced fixed
  workload qualifies only if it actually bounds those charges, such as a serial
  fixed workload whose client journals a reservation of each attempt's published
  maximum charge before sending and refuses an attempt that would take settled and
  unsettled charges past the total, even where the provider publishes no overshoot
  bound; an estimate, log, alert or promise to monitor does not. If the bound or
  control is unestablished, keep paid execution blocked and recommend a bounded
  alternative or return the unresolved scope or budget choice to the user.
  Explicit spending permission remains required; within that authority, do not
  repeat approval for each step.
  Authors and reviewers check these requirements against recorded human intent,
  rejecting unjustified expansion or a missing control dependency before dedicated
  machinery is implemented; internal consistency or a late spend checkpoint alone
  is insufficient.
  Ordinary interactive harness use, local no-charge analysis and free hosted CI
  require no experiment accounting, spend allowance, invocation pool or controller.
  Public visibility plus a resolved standard GitHub-hosted `runs-on` establishes free
  runner execution: no billing check. Private hosted jobs, larger runners and paid
  services retain spending controls; self-hosted execution needs host and resource
  authority. Free CI retains bounded timeouts, backoff and unexplained-failure stops;
  avoid redundant overlapping retries. Paid options stay gated. A tool that launches
  a metered experimental run remains within this rule.
