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
  treatment; a one-use slot already consumed; new spend or an unapproved resource; live
  activation or publication; or the end of the allowance. On host-load refusal,
  park `--reason quiet` without spending the allowance. For attended work, resume
  on the user's all-clear. While the user stays reachable, handing over the
  host covers in-scope, no-charge local attempts within stated limits until
  the agreed end. Ask once at launch to extend single-invocation approval.
  Taking the live desktop still asks each time (Processes).
- Ask once for a prepared sequence of external or host steps. Work back from
  one bounded outcome, including discovery and verification. Within existing
  authority, check dependencies, locks and the actual launcher before asking.
  Settle parameters by read-only preflight. Just before the first step, name
  each step and its scope, the shared rollback and any retry allowance above.
  Include foreseeable alternatives with explicit triggers, access and limits
  under one total cap. A network destination or extra location needs its own
  explicit coverage even as a fallback. Leave unknown targets out.
  For inputs allowed to move, propose selection at launch with a precise
  selection rule and allowed changes. Only if approved, revalidate and pin
  the selection before use. Never substitute for a fixed subject or reviewed tip.
  Name any predictable, deterministic file a target repo's commit hook
  regenerates (consumer, path and hook). Disclosure in the request brings
  it within scope. Undisclosed, non-deterministic or unrelated outgoing
  changes still stop. Approval covers each named service at that moment
  (Processes). Live desktop use still asks at its moment.
  Stop on any parameter outside the grant. A failed step or check stops
  the sequence unless the retry allowance covers it. A retry permitted
  under the twice-failed rule that succeeds continues the sequence under
  the same approval. Plan or task boundaries do not split the grant.
  Plan for independent results before collecting data. When one check hits
  its limit, report the gap and finish independent work the grant still
  covers within all remaining limits. For example, stop reading link text
  but finish byte counts if they need no more link reads. A shared stop
  or exhausted total cap ends both.
- For prepared sequences and queued steps, pin the reviewed tip. Name changed
  and validation paths in the request. Conflicts, failed focused checks or
  intervening base commits touching those paths stop execution pending renewed
  review or user decision. Otherwise existing approval covers a checked
  merge onto a descendant base. Record the refreshed pin on the task.
  Request a fixed base only when needed. Name blocked changes in the park.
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
