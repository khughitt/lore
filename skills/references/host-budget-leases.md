# CPU leases and container limits

## Quiet windows

Follow the unattended route in Decisions. A declaration and a successful
check grant no authority. In the capacity preview, `fits` means there is room,
`contended` means wait and `impossible` under the proposed window policy
means revise the request. Window jobs can share all online CPUs within
memory limits. Outside a window the usual limits apply.

The loop alone arranges isolation for each exclusive attempt. It holds
only authorized user timers. It leaves system timers running and waits
for a gap clear of interfering services. Leave all holds to the loop.
Recipes that need proof of isolation verify the outer receipt before
work. Only `host-launch` takes the lease for each pilot, pass, resume
or rerun. Leave mode changes and recovery to the window.

- Only a `covered` grant check permits the action. For `needs-decision`
  or `forbidden`, leave the blocked action for the report. Other eligible
  work can continue while the grant remains valid. Revocation ends the window.
- Keep the original result and disturbance evidence. A proven disturbance
  voids a pass or a failure. Only the loop may retry, within the declared
  allowance. An undisturbed failure stands.
- After close, check `quiet-window report` for deferred jobs, refusals,
  next steps and failed restoration. Count every offer, even authorized
  work never reached. Find refreshed pins in
  `$WORK_ROOT/ops/quiet-window/<window>/journal.jsonl`. After interruption,
  use the reported recovery commands. The operator can repeat
  `quiet-window close` and verify restoration in the report.

## Attended work

- Another running container (`docker ps`) or active lease (`host-budget show`) does
  not by itself make the host busy: never gate a run on either list being empty.
  `host-budget preview <task-id> --cpus N --memory SIZE` (adding `--container` as for
  `lease`) says whether the request fits now, changes nothing and exits as `lease`
  would (below); only `lease` grants it. Check separately what a lease does not cover:
  a port, subnet or name the run shares with something already running, and measured
  load (`host-load`) that leaves less than the run needs. Judge a condition such as
  "no concurrent heavy load" by the load measured now and the load a listed container
  or lease is expected to add during the run, not by its presence. Require an
  otherwise idle host only when the work needs one, as sensitive timing does, or an
  applicable instruction calls for it. Before parking or asking the user to wait for a
  free host, state the CPUs, memory and duration needed and what stands in the way.
- Where `host-budget` is installed, a CPU-heavy run the pilot puts at more
  than about an hour takes a lease sized to what it needs with
  `host-budget lease <task-id> --cpus N --memory SIZE`
  (adding `--container` when its work runs in a container), repeats that `lease` before
  each piece and runs the piece as `host-budget run --job <task-id> -- <cmd>`, and ends
  with `host-budget release <task-id>`. Splitting it into shorter pieces does not make
  it a short run: pieces run back to back are one run. `lease` exits 0 when granted.
  An open or yielded window also blocks outside leases and renewals until
  it ends. Check `host-budget window show` before interpreting exit 75.
  Outside a window, retry a 75 with `--wait <duration>` or park the task. While
  `host-budget show` lists another lease, a 75 is no reason to park for a quiet host;
  with no other lease held it means the mode in force has no room for the request by
  itself, and the run is parked for a quiet host as described in the global
  Processes rule. Exit 2 means never as asked
  (usage, a size no mode can grant, a job that is already running, a lease of another
  size already held, a damaged lease): correct what the message names instead of
  retrying, unless the message says to ask again, as it does for a second request while
  the job's first is still being answered. Exit 1 gives no permission by itself: ask
  again when the message says to; otherwise read `state` in `host-budget show --json`.
  `ungoverned` or `observing` means the host gives no leases by its policy: a native run
  that fits the mode's `burst.max_cpus` (`burst.ceiling` in that output) and needs no
  memory limit goes as a plain `host-budget run --cpus N -- <cmd>`, any other native run
  is parked for a quiet host (`tasks park --reason quiet`), and a container run is not
  started, since its limits come from the lease: park it until the host gives leases.
  Any other state (`enforcing`, `stopped`, `stale`), a `show` that itself fails, or an
  exit 2 whose message names the policy or another file and not the request, is a fault:
  the run starts in no form; report the `lease` message and the state, and park the task
  (`tasks park --reason environment`). Only the positive evidence of `ungoverned` or
  `observing` lets a run start without a lease; a failed or unknown governor never does.
  A container job passes the `OPS_BUDGET`, `HOST_BUDGET_MEMORY` and
  `HOST_BUDGET_CGROUP_PARENT` that `run --job` sets in its command's environment to
  `docker run --cpus --memory --cgroup-parent`, so the command expands them itself (a
  script, or a quoted shell), and never runs under a plain `host-budget run`, which sets
  `OPS_BUDGET` as a worker hint only and gives the container no lease, no memory limit
  and no cgroup parent.
- A policy can limit the memory of each plain `host-budget run` (`burst_memory.max` in
  `host-budget show --json`; `null` means no limit). A job that needs more than that,
  file cache aside, is killed whole and exits 137, with no message from `host-budget`;
  the scope's line in `journalctl --user` names the OOM killer. Do not rerun it
  unchanged. Find out whether it should need that much memory. If it should, take a
  lease with `--memory`, however short the job, and run it with `run --job`. Never move
  it to `run --no-scope` or straight into the session to avoid the limit, since neither
  has one.
