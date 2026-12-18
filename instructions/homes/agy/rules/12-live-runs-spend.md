---
trigger: model_decision
description: Read before asking for or running a live, host, external, quiet-window or metered (paid) operation, and before retrying one that failed.
---
## Decisions

### Common decisions

- When a live or host run can foreseeably fail before producing its result (a first
  run on a new backend, model, context size, host or isolation layer), the first
  request for it also asks for a retry allowance: how many attempts or how much wall
  time it covers, when it ends, and what stays fixed (runtime or subject under test,
  scope, approved mode, values and ceilings, isolation, acceptance or proof criteria,
  slots that may be consumed only once, and spend) rather than pinning an exact commit
  SHA over mutable test-driver or fixture plumbing. When a no-charge or bounded pilot
  gates a known finite follow-on batch under the same isolation, treatment and
  ceilings, ask once for the conditional sequence (pilot, then the named batch on
  pass) under one aggregate cap. Within the
  allowance, an attempt that fails with an established cause continues after its
  correction without a new request when the correction only restores conformance
  with what was approved: an environment repair, a setting the plan already fixes,
  a harness or fixture bug. The review and offline reproduction the plan requires
  still come first, every attempt reruns the preflight and the run's own gates
  without loosening them, and each conformance repair and attempt records a fresh
  exact evidence pin (revision or diff and focused check result) on the task before
  continuing. A failure without
  an established cause counts toward the twice-failed rule above. The run stops and
  asks on a correction that changes an approved value, ceiling, isolation or measured
  treatment; a one-use slot already consumed; new spend or a new resource; live
  activation or publication; or the end of the allowance. A refused host-load check
  stops it too: park `--reason quiet`; that does not use up the allowance, and the
  user's word that the host is free resumes it without a new approval. When the user
  hands over a host window for local work that incurs no charge, read it as such an
  allowance for in-scope attempts until the window ends, unless their words limit
  it; a prepared run whose request said one invocation asks once, at launch, to
  extend it to the window. Taking the live desktop still asks each time (Processes).
- Ask once for a prepared sequence of external or host steps (an install, a first
  run, verification of what it made, enabling a timer or service) whose parameters a
  read-only preflight has settled: just before the first step, name every step, its
  scope, any predictable, deterministic companion file a target repo's own commit hook
  regenerates (naming consumer, path and hook), the shared rollback and, where the
  rule above calls for one, the retry allowance. Disclosing that companion file in
  the initial request brings it within scope; any undisclosed, non-deterministic or
  unrelated outgoing change still stops. That approval is Processes' at-that-moment
  approval for each service it names; use of the live desktop still asks at its moment. Any
  failed step or check, or a parameter that differs from what was asked, stops the
  sequence unless a retry allowance covers it; a retry the twice-failed rule above
  allows that then succeeds continues it under the same approval. A plan or task does not
  split such a sequence into separate approvals as each step is reached.
- A prepared sequence or a step queued for a later window (a quiet-host landing, an
  overnight run) pins what was reviewed, not the base it was reviewed on: the reviewed
  change (a branch tip, merged onto the base as it stands at run time) and the
  conditions that invalidate it (a merge conflict, a failing focused check, base
  commits since review that touch the paths the change touches or its validation
  depends on, which the request names). Any of these stops the run under the rule above
  until the change is reviewed again or the user decides; a checked clean-descendant
  merge whose base commits meet none of them is not a parameter that differs, and the
  run records its refreshed pin on the task and proceeds. Only when the run needs a fixed base
  does its request say so, and its park names the work that must not land meanwhile.
  The park's next step says who runs it: an agent unattended, or a person who must
  run or attend it; and whether it needs no other agent sessions open on the host.
- Before asking for quiet time, consider existing evidence, an authorized share of
  capacity, a snapshot or brief exclusive access to records. Reserve only
  the phase that needs quiet. Record why, who runs it, session conditions,
  duration, prior refusals, remaining allowance, the reviewed subject and
  each phase's inputs and invalidators.
- Before preparing, booking, resuming or landing quiet work with Git inputs
  (including frozen images), or taking, using or releasing a fixed-base hold,
  read and follow `~/.agents/skills/references/quiet-git.md`. It covers pilot
  rehearsals, moving bases and fixed holds. Stop that step if unavailable.
- Before `tasks start` clears a park, compare the recipe and capture every
  valid pin's observed tip or its unchanged pinned commit. Missing, invalid
  or unknown required checks stop execution. Recheck host, allowance and
  inputs on every resume. Frozen work continues on verified immutable bytes
  even if a live source change blocks a later landing.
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
