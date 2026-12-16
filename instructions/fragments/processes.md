## Processes

<!-- rule:12e31cf7fafe40db95ec74909738b868 begin -->
- A smoke or live-run script an agent launches detached (`setsid nohup … & disown`, a
  background `bun`, `node` or `weston`, a tmux server) owns its cleanup: it records the
  pids it spawns and reaps them on its own exit and on the harness's stop (a `trap` on
  EXIT, TERM and INT, or killing the tmux session), so a closed terminal never leaves a
  child burning CPU in a dead `kitty-*.scope`. A process that must outlive the turn (a
  server a later step drives) is named in the end-of-turn report with its pid and how to
  stop it; before that report, `host-load --section session` (ops's `bin/host-load`, on
  `~/.local/bin`) lists what this session's scope left running; the done or park note
  records that result, and the report repeats only a process that survives. `host-load` also names the load a preflight refuses on
  and sweeps orphans across sessions; its `--kill` is the user's decision, not yours.
<!-- rule:12e31cf7fafe40db95ec74909738b868 end -->
<!-- rule:ba000efb53984b8f900cba2bef168728 begin -->
- A launcher that leaves a process running behind a tracked channel (the harness's
  shell tool, `ssh host cmd`, a hook) redirects all three of that process's standard
  streams (`</dev/null >log 2>&1`): a child that inherits stdout or stderr holds the
  call open after the launcher returns, and `&`, `nohup` and `setsid` close nothing.
<!-- rule:ba000efb53984b8f900cba2bef168728 end -->
<!-- rule:c7901a4e3f4f4928be74629fa3ac5f1c begin -->
- A process meant to outlive the session needs the user's approval at that moment (a
  persistent service is a host change), then starts as a transient user service:
  `systemd-run --user --unit=<name> --service-type=exec --working-directory=<dir>
  [-E VAR=value] <cmd>`, once `systemctl --user` answers and, for a launch over ssh,
  lingering is on (`loginctl show-user <user> -p Linger`; enabling it is the user's
  decision). When a precondition fails, report which one and launch nothing; `setsid` and
  `nohup` are no fallback. Its return means started, not ready, so a bounded readiness
  check (its port, a health command) follows; if that fails, stop the unit and report
  what its journal shows. Otherwise the report names the unit,
  `journalctl --user -u <name>` and `systemctl --user stop <name>`. Neither `setsid`,
  which leaves the process in the terminal's scope, nor `systemd-run --scope`, which
  runs it as systemd-run's own child with the caller's environment and blocks until it
  exits, is a service launch. A server that a later step of this session drives stays
  under the cleanup bullet above.
<!-- rule:c7901a4e3f4f4928be74629fa3ac5f1c end -->
<!-- rule:369c00284c7e47028337d6e8c06e41e7 begin -->
- Never end a turn waiting on work the harness does not track. Run a long check in the
  foreground with a timeout that covers it, or through the harness's own background
  mechanism; a job detached with `&` or `nohup` never wakes you, so no turn ends waiting
  on a monitor of one. Claude Code's background Bash (`run_in_background`) is stopped at
  its `timeout`, at most 2 h, and its unset default differs by mode (hq fact
  `headless-long-wait`): always set `timeout` explicitly to cover the run. A run
  longer than 2 h is split into resumable slices (an incremental job run in bounded
  passes, each under the limit, e.g. with `timeout --signal=INT`) or handed to a tracked
  process the user agrees to. A controller with a running child ends its turn only where
  the harness is known to start its next turn when the child finishes (Claude Code: yes;
  Codex: no — probed 2026-09-24 and recorded in ops `hooks/claim-guard`'s
  `CHILD_WAKES`), and otherwise waits with the harness's bounded wait, at its longest
  (Codex: `wait_agent` with `timeout_ms: 3600000`; for its own command, an empty
  `write_stdin` with `yield_time_ms: 3600000` in an exec cell whose first line is
  `// @exec: {"yield_time_ms": 3600000}`, capped by the `background_terminal_max_timeout`
  setting; each returns as soon as the child or command finishes), never a loop of
  shorter waits. A Codex `write_stdin` that returns after 300 s with the command still
  running means that setting is at its 300000 default: hand the rest of the wait to a
  fresh small-context child that watches the command, and wait on the child. Before each
  such wait, post one line naming what you await, how long it should take and the wait's
  limit; when it returns, post one status line.
  This outranks a harness's own shorter guidance: Codex's base instructions' 60-second
  cap on blocking waits and on gaps between updates, and the vendored superpowers
  `codex-tools` reference's 5–10 minute stretches. A worker's turn end is its final
  report: it reports and stops only when its assignment is complete or blocked on its
  controller or a person, never with its own check still running. A child's "waiting on
  background work" is unverified until you check that the process or its output exists;
  after a wake-up, report what you observed, never a notification that did not arrive.
<!-- rule:369c00284c7e47028337d6e8c06e41e7 end -->
<!-- rule:558c97f11b5d4a9ea13f1637c10bf95f begin -->
- Before committing to an extended run (a benchmark, capture, experiment, or sweep that
  takes more than a few minutes, and above all one that needs the user off the machine),
  first run the smallest version that exercises every gate end to end through its
  verdict, one case per check, plus one stop and resume (or recovery), and read the
  result; before admitting the full run, record what the pilot's dominant phase cost,
  finishing and cleanup included. Build the full run from resumable or incremental
  stages, parallel where they fit, whose completed output survives a stop; a monolithic
  run or a rebuild from scratch states why. Give each phase its own limit, sized from the
  pilot and covering its finishing and cleanup, and set any outer limit (a controller's
  wait, the idle-host window the user granted) to cover them, splitting or handing off a
  phase no harness limit can cover as the rule above says: an outer limit never stops a
  healthy phase that is still within its own. When a long run is refused or
  aborted partway, analyze the parts it completed before changing the environment and
  retrying; a second failure with no established cause goes to the user (Decisions).
  When asking for the machine, name the pilot and what it showed. Where `host-budget`
  is installed, a CPU-heavy run the pilot puts at more than about an hour takes a lease
  sized to what it needs with `host-budget lease <task-id> --cpus N --memory SIZE`
  (adding `--container` when its work runs in a container), repeats that `lease` before
  each piece and runs the piece as `host-budget run --job <task-id> -- <cmd>`, and ends
  with `host-budget release <task-id>`. Splitting it into shorter pieces does not make
  it a short run: pieces run back to back are one run. `lease` exits 0 when granted.
  Exit 75 means not now: retry with `--wait <duration>` or park the task. While
  `host-budget show` lists another lease, a 75 is no reason to park for a quiet host;
  with no other lease held it means the mode in force has no room for the request by
  itself, and the run is parked for a quiet host as below. Exit 2 means never as asked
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
  `OPS_BUDGET` as a worker hint only and gives no lease, no memory limit and no cgroup
  parent. A run that gets 75 with no other lease held, or that needs the whole host, is
  parked for a quiet host (`tasks park --reason quiet`). It resumes on the user's word
  that the host is free: run `host-budget mode night`, then take the lease, or start the
  plain run on a host that gives no leases, in that mode. Where `mode` exits 1 the host
  has no governor to hold a mode, and the run waits for the night mode by the clock. A
  plain `host-budget run` is never refused for lack of capacity, though it can refuse
  for a missing prerequisite; its worker count can differ between launches, and running
  work can slow when capacity shrinks. Runs one session launches together are wrapped in
  a single `host-budget run`, each run's worker count set to its part of `$OPS_WORKERS`
  (each child otherwise inherits the whole count), at least 1 each, in series when the
  count is smaller than the number of runs; never one `host-budget run` each.
<!-- rule:558c97f11b5d4a9ea13f1637c10bf95f end -->
<!-- rule:fd94c4f5761740cfaef4497c38d1a6ae begin -->
- A plan or runbook that verifies a rollout across hosts and profiles verifies one host
  and one profile end to end, and treats the other hosts and profiles configured by the
  same process (the same installer, links and settings source) as covered: an issue that
  shows up on one of them later is debugged then. A different harness, or a host or
  profile reached through a different configuration path, gets its own end-to-end check.
  An obligation a tool measures per host, such as a `test-latency` verify, is not a
  rollout check and stays per host.
<!-- rule:fd94c4f5761740cfaef4497c38d1a6ae end -->
<!-- rule:019b1ebc42524f6689c223c58ca6cadf begin -->
- Before `tasks done`, every deferred finding of the closing task (a `minor (deferred)`
  ledger line, a deferred finding in a `verified` gate note, or a deferral the closing
  note names) has an open owner. Either file one follow-up task for all of the closing
  task's deferred findings, with `--source <closing-task-id>` and each finding and its
  suggested fix in its body, or note each finding and the closing task's id on an
  existing open task that covers them. A `verified` gate names that owner first in each
  deferred finding (`minor deferred <owner-id> <text>`, which `flow-state check`
  enforces), and the done note names the owning id. A park needs no owner, since the
  parked task stays open. The follow-up carries no `concerns:` note: a deferral is a
  review finding before close, not a shortfall found after it.
<!-- rule:019b1ebc42524f6689c223c58ca6cadf end -->
<!-- rule:45c689924ee64a9c93e94a71f332a1d3 begin -->
- A task that spans sessions keeps its inputs where a reboot cannot take them. Its
  scratch lives in a per-task directory on persistent host-local storage off the synced
  tree, `$WORK_ROOT/<project>/<task-id>/` (on a host without `WORK_ROOT`, ask the user
  where rather than inventing a path). tmpfs (`/dev/shm`, `/tmp`, `/run`) holds only
  per-run copies made from that persistent canonical copy. Note directory creation
  immediately (host, path, purpose and current task owner; contents still mutable),
  then use `~/.agents/skills/references/retained-item-card.md` to record and
  checkpoint it at park, done or disposal. Supported work and flow-trial units
  that keep its rules follow “Retained items and plan workspaces” in
  `~/.agents/skills/references/supported-workflow.md` for complete retained-set
  accounting. Early-stage work follows Decisions' preservation duty.
  A resume or post-compaction recovery checks that the
  specific canonical inputs it needs exist and match their recorded hashes before
  relying on them or claiming an idle-host window or the user's machine, without an
  unsolicited whole-container manifest.
<!-- rule:45c689924ee64a9c93e94a71f332a1d3 end -->
<!-- rule:0c5fc9cf30154db6b11fb7f73662249a begin -->
- Work that takes the live desktop (opens windows on it, moves focus, switches
  workspaces, captures the screen) is a host-use action, and approving a plan does not
  grant it. Prefer a nested or headless compositor where the project has one; otherwise
  ask at that moment, naming what will appear and for how long, or `tasks park --reason
  quiet` the work. A retry or a later capture asks again rather than reusing an earlier
  yes.
<!-- rule:0c5fc9cf30154db6b11fb7f73662249a end -->
<!-- rule:a941cf1e2d044f1b9eb509074ad01504 begin -->
- A dispatch that asks a subagent to write its report to a file names that file
  `<slug>-report.md` (`task-3-report.md`, `audit-report.md`), never a `.md` name
  starting with `report`, `summary`, `findings` or `analysis` in any case
  (`report.md`, `Summary-x.md`, `findings.md`). Claude Code refuses a subagent's write
  to those names ("Subagents should return findings as text"), and the whole report
  then lands in the subagent's final message instead of the file. hq's
  `subagent-write-refused` capability fact records the rule and its probe.
<!-- rule:a941cf1e2d044f1b9eb509074ad01504 end -->
