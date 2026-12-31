## Task notes for outcome measures

<!-- rule:986dd690d14b42a1a7ca315e475ff7c2 begin -->
Two note shapes are read by obs's outcome measures; each lands on its task exactly
in this form.
<!-- rule:986dd690d14b42a1a7ca315e475ff7c2 end -->

<!-- rule:96745a06cd69497b8ffe0511c66bda2f begin -->
- Each review of a spec, plan, implementation or other file deliverable (kind `report`)
  is recorded on its task once, before anyone acts on it, as a typed round: the reviewer
  writes its review as JSON in the submitted shape of flows'
  `flow/schemas/review-record.schema.json` (flows
  `docs/flow-machine.md`, Review records and decisions) and, as its last step, runs
  `~/.agents/bin/review record <task> <file>`, then returns the handoff it prints. A
  Claude Code Agent-tool subagent returns its file instead (below).
  The command reserves the round number from every writer's records, observes the
  reviewer's identity, attaches the record and its rendered report, and writes the
  round's `review:` note, with the `review regime:` companion when the document
  carries a `regime`. A retry of the same document finds the published round instead
  of adding one. Apart from a missing companion (Trials), no one writes a `review:`
  or `review regime:` note by hand for a round the command takes. The note has this
  shape:
  `review: <spec|plan|impl> round <n> — verdict: <revise|accept>; findings: <label> <count>, … | none; reviewer: <harness/model@effort | harness/model | harness | human>`
  (`review: plan round 2 — verdict: revise; findings: P1 1, P2 3; reviewer: codex/gpt-6.1-sol`).
  A `report` round's note begins `report review:` instead and counts toward no gate or
  measure.
<!-- rule:96745a06cd69497b8ffe0511c66bda2f end -->
<!-- rule:c7937306f4db45d889f8b03b97b7424a begin -->
  The command observes the reviewer's identity, so a brief asks a reviewer for no
  harness, session, model or effort, and a reviewer whose command runs looks none up.
  A Claude Code Agent-tool subagent does not run the command: it carries its parent's
  session, which would be credited with the round. The dispatching controller says so in
  the brief. The subagent saves its JSON outside the reviewed checkout and returns the
  path and no session, and the controller records it, before acting on findings, with
  `~/.agents/bin/review record <task> <file> --fallback-for claude-code:<agentId>`, the id
  its Agent result gives. Such a subagent gives no session, in this or any other review;
  the controller adds its agent id. A reviewer with a session of its own (a pair partner,
  a Codex or agy child, a shell-launched `claude -p`) records its own round.
  When a reviewer with its own session could not run the command, it saves its JSON
  outside the reviewed checkout (where the dispatch names, when it names a place) and
  returns the file's path, its own `<harness>:<session>` and why it did not record it. The
  controller (or the recipient when there is no controller) records that file with
  `~/.agents/bin/review record <task> <file> --fallback-for <harness>:<session>`,
  naming the reviewer's session, before acting on findings, and notes why.
  A controller that has a task for a review names it in the request. A review that has no
  task is written as prose by the route Decisions gives for a review with no task, and
  no round is recorded.
  A reviewer that must give its session prints only its own harness's variable:
  `CODEX_THREAD_ID`, `ANTIGRAVITY_CONVERSATION_ID`, `PI_SESSION_ID` or, outside a
  subagent, `CLAUDE_CODE_SESSION_ID`. It states a model or effort only if it already
  knows it, and otherwise says unknown. A reviewer never prints the environment, by any
  command or for any purpose, filtered or redacted output included, and a brief never asks
  it to. That covers `env`, `/proc/*/environ`, and `printenv`, `set`, `export` or `declare`
  without a variable name, whatever the options. It reads only named variables that hold no
  credential.
  A worker handed review findings (resumed or freshly dispatched) records nothing; when a
  round is missing, it says so in its report for the controller to record. A session
  reviewing its own work records the round itself.
<!-- rule:c7937306f4db45d889f8b03b97b7424a end -->
<!-- rule:f8ca50a059d941f2a8ee677a59d71f7c begin -->
  `n` counts from 1 per task and artifact; a re-review after a revision is the next
  round; a short acceptance is still a round. The flow `verified` gate stays a
  disposition record, not a round.
  Brainstorming's builder check counts as a `review: spec` round, recorded the same
  way: its verdict is `revise` when it raises questions to answer in the document or
  bring to the user, and `accept` when it raises none.
  The receiving controller, author or worker checks what landed with
  `~/.agents/bin/review show <task> --kind <kind>`.
  A human's review keeps `reviewer: human`: flow's typed human gates record its
  spec and plan rounds, and on a flow task a person's rulings on findings go through
  `~/.agents/bin/review decide`, never a hand-written round. On a task outside flow,
  a human review is written by hand in this shape, numbered after the artifact's last
  round in `~/.agents/bin/review show <task>`. The user's approval of a spec or plan is
  a human review, conditional or not: outside flow, the session that receives it writes
  it as a round of its own with `verdict: accept`, counting any conditions in `findings`
  (`findings: condition 2`). When it follows a peer's `revise`, the peer's round stays
  as recorded. Never repeat by hand a round a flow gate wrote. This shape measures only
  spec, plan and implementation reviews; a person's review of anything else is a plain
  task note that does not begin with `review:`.
<!-- rule:f8ca50a059d941f2a8ee677a59d71f7c end -->
<!-- rule:86172e9df3bc47369bde0a298b8a292a begin -->
- When you file a task because work closed as `done` fell short, changed, or grew,
  note it on the new task at filing: `concerns: <task-id> <defect|change|extension> — <one line>`.
  `defect`: the closed work did not do what its task asked or broke something that
  worked; `change`: it did what was asked and something different is now wanted;
  `extension`: new scope built on it. A finding before close is a review finding,
  not a concern.
<!-- rule:86172e9df3bc47369bde0a298b8a292a end -->
<!-- rule:ec43a27bb01f433c987c440ffd2e82cc begin -->
- A task that fixes an agent behaviour already seen to recur (the user says it repeats,
  or an earlier fix for it closed as `done`) states in its body, before the fix lands,
  what is counted, the level it must fall to and how long it must stay there. The fix may
  close once it is live. An open task at the same priority, deferred to its check date if
  need be but never shelved, holds the goal until that is met. Where nothing counts the
  behaviour, a dated hand check of a stated number of later sessions serves; no new
  metric or tool is required. Ordinary bug fixes and first reports are outside this rule.
<!-- rule:ec43a27bb01f433c987c440ffd2e82cc end -->
