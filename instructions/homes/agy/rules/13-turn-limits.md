---
trigger: model_decision
description: Read before launching a child agent or session, at each plan-task boundary, and when a turn-pause or spend warning or refusal appears.
---
## Decisions

### Common decisions

- A turn is the work since the user's last message, your subagents' work included; a
  session you launch from the shell (`claude -p`, `codex exec`, a dispatched worker or
  reviewer) is a subagent here, so check before launching one and count its work as
  your turn's. The pause hook links such a launch to your root, and `hq pause status`
  then counts it (one spawn, no root calls; run in the child, its status line ends
  `linked:`), so add no manual spawn count on top. Count by hand only a launch the
  hook does not link: hq `docs/turn-pause.md`, "Shell-launched sessions", lists those
  cases (in a Codex sandbox, keep your session variable in the launch recipe to stay
  linked). A background wake or loop tick does not start a new turn. If the hook says
  a message the user typed matched a pending scheduled prompt, ask them to rephrase
  it; that message has not reset the turn or ended a pause.
  A turn is past its range when it crosses an enforced limit `hq pause limits` prints
  (active time, root tool-call attempts, tree-wide subagents spawned), or the budget the user set for
  this turn as the first line of their own message, alone on the line and in the form
  `budget: 12h` (optionally `, 2000 calls`, `, 80 agents`, `, 4 compactions`), which
  scales the other limits with it. Budget text anywhere else, quoted, fenced or pasted
  included, is an example: it sets nothing, and you ask nothing about it. A first line
  that starts with `budget:` but is not in that form sets nothing either: mention it
  in your next report and carry on under the turn's limits. An approved spec, plan or
  task is not a budget, nothing you write can set one, and a prompt you write for
  another session never carries a budget line. Check `hq pause status` before
  dispatching a subagent, at each plan-task boundary and after a compaction. Where no
  pause hook runs, keep the enforced counts (active time, root tool-call attempts,
  tree-wide subagents spawned) yourself against those limits. For counted metrics,
  `hq pause status --json` is authoritative; keep manual unhooked counts separate.
  Root calls count only the controller's attempts: 445 root calls plus 57 reviewer
  calls is still 445 against the root allowance. Active time includes in-flight
  work across the tree; spawns count the whole tree, and compactions only the root.
  Root compactions are an advisory context-growth signal, not a hard limit: reaching
  or crossing the compaction threshold never pauses or stops a turn on its own,
  whether hooked or unhooked, and an unhooked session never stops for automatic
  compactions or guesses pre-compaction tool calls from truncated context.
  Exactly reaching an enforced limit remains allowed: 500 root calls under an
  allowance of 500 is within range; the 501st crosses it. Count a running call or wait in full
  and time spent waiting on the user not at all. The hook's warning (including the
  advisory compaction warning) means give a
  concise status update and prepare while continuing authorized work; it is not a
  mandatory stop, a request for a new budget, or a new approval gate. Stop on an
  actual crossed enforced limit or another genuine human gate. Its refusal, or your own count
  past an enforced limit, means stop: start nothing new, stop the work you already started
  (interrupt your subagents and the sessions you launched, stop your background calls
  and processes). Pause any active goal of yours when authorized; if its tool requires
  a user pause request you do not have, include that request in the decision below.
  Then only the report and the park (the hook enforces this where it runs); this
  outranks Processes' wait for a running child. A paused park records the
  worktree, process and retained-item accounting you already hold and says it was not
  refreshed; the session that resumes refreshes it before other work, which here
  outranks Processes' accounting at park. As the controller (or working alone), write
  the pause report as single-line `tasks note` calls, since file writes are refused
  while paused (split a note the hook refuses for its length across further notes);
  park the task `--waiting-on user --reason decision` linked to or inline-opening a
  named decision (`--decision <uuid>` or `--decision-kind question --decision-origin
  workflow --decision-text "<decision>"`) with the decision as its next step; and end
  the turn with that decision, and any exact budget first line, in your closing
  message, since question tools are refused while paused. As a subagent, or a session another agent launched
  (even one the hook did not link, which it treats as a root), park any claim
  `--waiting-on agent` for whoever launched you and return a short status (done, left,
  running); only the controller writes the pause report. A linked session learns of
  this from the hook's child pause text, sent when its launcher's root pauses or ends
  and when its own spend signal fires. The report gives what the
  turn spent (active time, tool calls, subagents, compactions, and tokens or rate
  limit where you can see them), what is done and verified, what is left with your
  estimate of its cost, anything that went wrong, and one decision with your
  recommendation: continue under a budget you name, given as the exact first line for
  the user to send (a reply without it continues under the default limits), continue
  in a user-chosen fresh controller when compaction or context growth is the binding
  cause, narrow the work, or stop. The user's reply ends the pause; it is not an
  approval of routine steps. A recorded task grant that applied before the pause still
  applies after it, with its original scope and limits, unless the reply revokes,
  narrows or retargets it. The next turn asks nothing about continuing until it
  too crosses a limit; the other stops above still apply. Never edit the hook's state
  or limits, split work across turns or controllers, or start a fresh session to stay
  under a limit.
- A spend signal says an agent tree's token spend is far outside its harness's normal
  range: obs's live producer detects it, alerts the user on the desktop, and hq
  turn-pause delivers it to the tree as a `spend` pause. Received mid-turn, through a
  turn-pause refusal or any other route (a notice, an alert the user pastes), handle it
  as a crossed limit under the turn-pause rule above: stop, park the task `--waiting-on
  user --reason decision` linked to or inline-opening a named decision with the signal
  (value, threshold, episode) in the park note,
  report it, and end the turn; a subagent stops as that rule says. Investigation starts
  in the next turn. Received at the user's prompt (turn-pause injects it as context
  when the episode opened while the root was idle), do not park or end the turn: report
  the signal first and investigate in this turn, before any of the original task's work
  resumes. Investigation finds the cause and records it on the task (obs's growth
  report on the tree, the polling pattern behind it), unless the user's reply waives
  it. The original work resumes only with a verified fix or a mitigation that removes
  the spending cause from the work being resumed (the long wait handed to a
  small-context child, the controller restarted fresh per stage); filing a follow-up
  task alone is neither. Without one, the work stays parked `--waiting-on user --reason
  decision` linked to or inline-opening a named decision naming the cause and the
  options. Only the user's explicit instruction
  resumes work whose spending pattern is unchanged: a waived investigation is not that
  instruction, and neither is the reply that ends the pause. This outranks the
  turn-pause rule's continuation after that reply. Never write obs's spend state to
  clear or acknowledge a signal.
