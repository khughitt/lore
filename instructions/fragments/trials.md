## Trials

<!-- rule:b2d5d7b434c74989a11e2b7a88dcd829 begin -->
After `tasks start`, run `~/.agents/bin/trial-arm <id>` and follow what it prints.
`flow on` runs the task under the flow skill and `flow off` without it, whatever else
would choose it; `not enrolled` lines end with the routing. `flow on (continuing: …)`
keeps a task under flow to closure, whatever the default.
`flow on (default; scope: code)` runs a task that changes a code checkout under flow.
A planned task delivering only its reviewed design document may also run under flow,
its spec declaring that (flows `docs/flow-machine.md`, Document close). Any other task
runs as before. Under flow, its states replace the superpowers process skills
(brainstorming, writing-plans, executing-plans, subagent-driven-development,
finishing-a-development-branch); their implementation skills stay usable. A unit's
tasks share its arm, and neither arm changes a task's `process`. Only the user
overrides an arm: record it with `tasks note <id> "arm: <trial> — override: <why>"`.
If it exits non-zero, show the user its error and choose neither until they answer.
<!-- rule:b2d5d7b434c74989a11e2b7a88dcd829 end -->

<!-- rule:00bc708d91bf4a1b80ce498d206479e4 begin -->
The reviewer effort trial is closed and draws no new assignments. A review of a task
without an `effort: reviewer-effort-1` note needs no lookup. On any task, neither does a
headless review process of any harness, or a paired, human, relayed or builder review.

For a task that has the note, before dispatching an independent native model review, run
`~/.agents/bin/review-effort <task-id> --harness H --model M` and parse its JSON. With
`status: assigned`, set the `assigned` level through the native child setting: Codex's
`model` and `reasoning_effort` in an isolated fork, or Claude Code Agent's `effort` on a
non-fork child. If the level cannot be set, resolve that before launching; prompt wording
does not set it. Any other status keeps the ordinary review policy. A nonzero exit, a
missing helper or invalid JSON is an error to resolve, never read as a level.
<!-- rule:00bc708d91bf4a1b80ce498d206479e4 end -->

### Review briefs and regime

<!-- rule:6e47fe41e61e4fa4a39e084d05e7a8a1 begin -->
Every brief includes the affected projects' stages, the effective process,
the applicable safeguards and the named consumer obligations. Confirm the
review is needed and choose the rubric before dispatching it. A cross-project
review grades each affected part using that project's obligations.

Prefer an independent reviewer that runs a different model from the author's, ideally of
another model family, where one is available and its launch is authorized. This preference
authorizes no launch.

- `rubric: early-1`. Grade a defect or a missed explicit obligation. In
  experimental work, missing compatibility code, a speculative migration or
  broad tests alone do not count as findings. A missing named consumer update
  can be Important for pre-release. Updating the consumers together fulfills
  their compatibility obligation.
- `rubric: supported-1`. Use the supported grading criteria and existing evidence
  and review workflow. Use this marker for a retained flow-trial unit or a
  combined review that includes supported work. Name the
  user-facing consequence of each finding and check the applicable explicit
  contracts.

Copy the marker from the applicable grading text into the brief. Bump its
number only when the corresponding grading criteria change.

Give each applicable review document a `regime` (stages, process, rubric), from which
`~/.agents/bin/review record` writes one matching companion beside the round's
`review:` note:

```text
review regime: <spec|plan|impl> round <n> — stages: <prefix>=<stage>[,<prefix>=<stage>...]; process: <direct|planned>; rubric: <early|supported>-<positive revision>
```

Use the effective process and the marker copied into the brief. List distinct
prefixes in sorted order. When a recorded round still lacks its companion, the
controller adds that one note by hand, matching the task, artifact and round of the
existing `review:` note.
<!-- rule:6e47fe41e61e4fa4a39e084d05e7a8a1 end -->
