# Context selection

Type: data model, guide; document types 1. Covers the selection context (schema 1,
`instructions/selection-context.json`), the applicability file
(`instructions/applicability.toml`), the selection record (schema 1) and the `lore context`
commands. Band change workers requesting global context are the live selection
consumer. The personal and work Claude homes share one selected-file and start-hook
delivery route, wired by hq; every other home links the full artifact. For agy, lore also
generates the artifact as rule files ([Rule-file homes](#rule-file-homes)). The package is
`src/lore/context/`; the assembler and the manifest format are in
[instruction-formats.md](instruction-formats.md).

## What selection reads

`lore context select` reads `instructions/AGENTS.md`, its version 2 manifest and
`instructions/applicability.toml`. The home generator also reads a home context.
These selections compute decisions from supplied facts. The checkout lookup and
start hook collect their checkout facts through Git, `tasks where` and local files.

Before selecting, the reader verifies that the artifact's sha256 equals the manifest's
`artifact.sha256` ("run just assemble" when it does not), that every rule range starts at
a line start and ends with a newline, and that each range hashes to its manifest sha256.
Any failure refuses the selection.

When any corpus input or home input or output is staged, the reader and home
freshness check take the complete set from the index via `git show :<path>`. The
index determines which files are present. Otherwise checks read the working tree. Git calls on any repository other than the checkout `bin/lore`
runs from drop the variables `git rev-parse --local-env-vars` names, so a commit hook's
`GIT_DIR` or `GIT_INDEX_FILE` cannot redirect them.

## Selection context

A JSON document, schema 1. `facts` and `duties` may be left out; `{"schema": 1, "name":
"empty"}` is the empty context.

```json
{"schema": 1, "name": "band-worker",
 "assembled": {"by": "lore test fixture", "at": "2026-11-26"},
 "facts": {"actor.harness": {"value": "pi", "source": "band launcher"},
           "actor.shell": {"value": null, "reason": "hq records no shell fact for pi"}},
 "duties": {"held": ["edit-code"],
            "withheld": [{"duty": "worktree-lifecycle", "source": "band brief: \"Never create or remove worktrees.\""}]}}
```

Every fact is `{value, source}` or `{value: null, reason}`. A fact left out is unknown.
A known `false` is a known value. Names, types and values outside the vocabulary are
refused, never read as unknown.

| Fact | Type and values |
| --- | --- |
| `actor.harness` | claude-code, codex, agy, pi, opencode |
| `actor.model` | any name; used by no entry |
| `actor.role` | root, worker, reviewer, search |
| `actor.interactive` | true, false: whether a person reads this actor's messages |
| `actor.shell` | bash, zsh |
| `actor.skills` | native, shell, none: how the harness loads a skill |
| `actor.child_wake` | true, false |
| `target.project` | any prefix |
| `target.stage` | experimental, pre-release, supported |
| `target.profile` | list of names |
| `target.family` | guild, verifiably, none |
| `target.test_policy` | broad, off |
| `target.code_guide` | true, false: the root guide cites a code guide |
| `target.test_front_door` | true, false: the justfile defines `test-fast` |
| `host.host_budget` | true, false: `host-budget` is installed |
| `moment` | launch, session-start |

Duties say what the actor may do: `edit-code`, `commit`, `run-tests`,
`worktree-lifecycle`, `task-records`, `integrate` (push, merge, PR), `file-feedback`,
`trials`, `ask-user`, `dispatch` (launch child agents), `run-reviews` (request or run
review rounds), `host-services` (start persistent or detached processes), `desktop`,
`spend`. A duty is held, withheld (with the launcher's words that withhold it) or, in
neither list, unknown. A duty is never inferred from a role.

Two readings the entries rely on:

- `actor.interactive` is about who reads the actor's messages. A rule that also says what
  an unread actor writes in a task record, a ledger or a report to its controller is not
  covered by that test alone; such entries carry the governing duty as a second
  alternative.
- `worktree-lifecycle` covers creating a worktree, hydrating it, reporting a missing setup
  route, preparing its baseline and removing it, not only `git worktree add` and `remove`.

## Applicability file

One TOML table per rule: `[rule.<32 hex>]` names `rule:<32 hex>`. A rule with no entry is
always selected.

```toml
[rule.5b1c2e9a734c498fb8285b1eb1cba9cf]  # Shell syntax boundaries
when = [{ fact = "actor.shell", in = ["zsh"] }]
note = "Under zsh"
rule_sha256 = "d920966d…"

[rule.046dfb8c365f454a86390b6b4167e487]  # Read-only reviewers and saved reports
any = [
  { when = [{ fact = "actor.role", in = ["reviewer"] }] },
  { governs = ["run-reviews"] },
]
rule_sha256 = "1496d212…"
```

| Field | Meaning |
| --- | --- |
| `when` | Tests, all of which must hold. A test is `{ fact, eq = v }`, `{ fact, in = [...] }` or `{ fact, not_in = [...] }`. |
| `governs` | Duties the rule is about; holds when the actor holds at least one. |
| `any` | Alternatives, each with `when`, `governs` or both; holds when one holds. Not combined with top-level `when` or `governs`. |
| `accompanies` | For a lead-in: selected only with at least one listed rule. Carries no tests and lists no other lead-in. |
| `requires` | Rules selected whenever this one is. |
| `by` | The earliest decision the rule can change: launch, session-start or first-edit. Recorded; nothing uses it yet. |
| `note` | Why, for the reviewer. |
| `rule_sha256` | Required: the manifest hash of the rule text the entry was written against. |
| `reviewed` | The entry's review digest, present only once the user approved it. |

`eq` takes a scalar fact; `in` and `not_in` take a list. On a list fact (`target.profile`),
`in` holds when any element is in the set and `not_in` when none is.

## Evaluation

Per entry: if any fact a test names is unknown, or any governed duty is unknown, the rule
is selected (reason `unknown-fact`), whatever the other tests say. Otherwise the entry
holds when an alternative has all its `when` tests true and, if it has `governs`, one of
those duties held.

Over the corpus, in order:

1. P: every rule with no effective entry, every rule whose entry holds, and every lead-in.
2. C: P closed under `requires`, read from every entry in every review state. A rule
   restored this way has reason `required-by`.
3. A lead-in leaves when none of its companions is in C and no other rule in C requires
   it (`no-companion`). A rule required only by a removed lead-in stays.

Reasons in the record: `no-entry`, `stale`, `proposed`, `unknown-fact`, `entry-holds`,
`no-tests`, `required-by`, `test-false`, `no-companion`.

## Review state

An entry is `stale` when its `rule_sha256` no longer equals the manifest hash: the rule's
text changed. A stale entry omits nothing in any mode, and `check` reports it as a
warning, not a failure.

Otherwise it is `reviewed` when `reviewed` equals the digest of its canonical content:
every field but `reviewed`, `rule_sha256` included, plus the sorted list of rules whose
entries require it. Anything else is `proposed`. Live selection applies only reviewed
entries; shadow selection (`--shadow`) applies proposed ones too.

Because the digest covers incoming requirements, an approved requirement cannot be
dropped by an unapproved edit, in either direction:

- Removing `requires` from an approved entry, or removing that entry, returns the
  required rule to proposed, so it stays selected in live mode until reviewed again.
- Adding a new entry that requires an already reviewed rule also returns that rule to
  proposed until it is approved again.

`lore context approve RULE_ID...` writes the `reviewed` digests, directly after each
named table's header, and is the only command that writes. It refuses, writing nothing,
when `check` reports a problem, a named rule has no entry or its entry is stale. It runs
only for entries the user approved, in a change that cites the approval.

## Cutting

An omitted rule's lines are removed from the artifact. Everything else is kept, with two
exceptions next to a removal: a heading whose section lost rule text and keeps no rule
and no generated block is removed with that section's connective text, and a blank-line
run that a removal touched collapses to one blank line (none at the file's edges).
Headings and fences follow the assembler's patterns. With nothing omitted the output is
the artifact byte for byte, which `check` verifies for the empty context in both modes.

## Commands

These commands read the checkout `bin/lore` runs from. The deployed checkout lookup
resolves the registered Lore checkout through `tasks`.

- `lore context select --context FILE [--shadow] [--json] [--record FILE]`: the selected
  text; `--json` prints the record instead; `--record` writes the record and prints the
  text.
- `lore context explain --context FILE [--shadow]`: rule rows with decision,
  reason, rule id, bytes and the facts used, then the selected and artifact byte counts. Human output uses
  labelled continuations when its columns do not fit. It uses 100 columns when
  terminal width is unknown.
- `lore context check`: problems on stderr with exit 1; stale-entry warnings on stderr
  with exit 0. `just check` and the documentation-only pre-commit check run it.
- `lore context homes` generates the home files and manifests, and each rule-file home's
  files, from the working tree. `just assemble` runs it after the instruction assembler.
- `lore context approve RULE_ID...` records approved entry digests. See Review state.
  Regenerate home files after changing entry review state.
- `lore context checkout-rules [--home NAME] [--generation ID] [--path DIR] [--json]`
  serves the routed rules for a checkout. The defaults are `claude`, the current
  generation and the current directory. JSON includes the fact evidence, served
  generation and its source commit when verifiable. A working generation
  without a matching commit and a degraded lookup both set `replayable` to false.
- `lore context project --home NAME --cells FILE [--json]` reports launch bytes
  for recorded checkout cells. Each JSON cell has `name`, `facts` and
  `preexisting_hook_mean`. The last field is the unrounded mean in bytes of all
  preexisting start-hook parts. `F` is home-file bytes and `B` is block bytes.
  `replaced` is zero. `H = preexisting_hook_mean + B - replaced` and `U = F + H`.
  JSON also includes the input hashes and generation.

Argument and input refusals print `lore context: <message>` and exit 1. A checkout
lookup that cannot serve the generation prints its recovery line on stdout and
exits 2, including when `--json` was requested.

## Selection record

Schema 1, keys exactly:

| Key | Content |
| --- | --- |
| `schema` | 1 |
| `mode` | `live` or `shadow`; no live delivery may use a shadow record |
| `context` | the context as supplied |
| `corpus` | `artifact_sha256`, `manifest_sha256`, `applicability_sha256` (null when absent), as read |
| `selector` | `sha256` over the package's `src/lore/context/*.py` (relative path and file hash), `commit` (`git rev-parse HEAD` or null), `clean` (no change to the package or the three inputs) |
| `replayable` | true only when `selector.clean` and a commit is known |
| `rules` | per rule in artifact order: `id`, `decision` (`include` or `omit`), `reason`, `detail` (facts and duties used, unknown names, requiring rules), `bytes` |
| `output` | `sha256` and `bytes` of the selected text, `artifact_bytes` |
| `delivery` | null; filled by whoever delivers |

The record says what was selected and from what. It is not evidence that a session
received or followed the text.

## Checks

`lore context check` fails when a table key is not a live rule; a fact, duty, operator or
`by` value is outside the vocabulary; `eq` is used on a list fact or `in`/`not_in` without
a list; a test value is outside the fact's values; an entry mixes top-level tests with
`any`; a lead-in carries tests or lists another lead-in; `requires` or `accompanies`
names a rule that is not live; `requires` has a cycle; `rule_sha256` is missing; or the
empty-context selection differs from the artifact in either mode.
It also fails on a home file or manifest that differs from a fresh render, and on each
rule-file refusal listed under [Rule-file homes](#rule-file-homes).

## Band delivery

Band declares the launch context from the resolved worker grant, the actual brief,
version-matched Pi capability facts and the worker's checkout. It runs
`lore context select --context FILE --record FILE` against the registered Lore root,
verifies the record and raw stdout, and rejects a selection whose corpus differs from
Band's configured global source. Band writes and reads back the selected bytes before
launching Pi. In the attempt-owned record it adds `declaration` and fills `delivery`
with the relative path, SHA-256 and byte length. A selection or publication failure
ends the attempt before a prompt. Band records persisted receipt separately.

The selector reads no live state. Every fact comes from the supplied context.
`by` records a deadline for future delivery work.


## Home files and checkout rules

`instructions/homes/claude.json` declares the facts shared by readers of the
personal and work Claude homes. The generator selects the live rules for those facts.
A current applicability entry can route a rule to the hook when it depends on a
checkout or host fact, its other facts are known in the home, and its tests name
no duty. Rules joined by `requires` or `accompanies` stay in the file when selected.
A proposed entry can route a rule. Only reviewed entries can omit rules on known facts.

The generated `claude.md` gives the generation and explains how to obtain the
checkout block before working in each checkout. The matching
`claude.manifest.json` records the input hashes, routed IDs and hashes in artifact
order, omitted IDs and reasons, home size, and home hash with the generation slots
blanked. The generation is the first 16 hexadecimal digits of the SHA-256 of
the canonical manifest data with its generation field removed. The writer replaces
the manifest first and then the home file. `lore context check` compares both
with a fresh render and checks the success, degraded and recovery size bounds.

`lore context checkout-rules` uses `tasks resolve lore --json` to find the registered
Lore checkout. It reads the current generation from disk. For a different
generation it walks the home manifest's Git history newest first, reading the
inputs at the first matching commit. A lookup whose generation is unavailable
prints the full-artifact recovery line. If only applicability or home context
drifted, lookup prints every routed rule and the reason. Artifact, manifest and
routed-rule hash failures give the full-artifact recovery line.

The checkout reader uses the Git top level for `.tt.toml`, `AGENTS.md` and the
justfile, `tasks where` for project and stage, and `PATH` for `host-budget`. It
follows vendored `tt` for `test` and `test-fast`, ignoring the per-run `TT_FORCE`
override. A policy that skips both supplies `off`, and one that runs both supplies
`broad`. Partial coverage or a policy error leaves the policy unknown and both
branches are kept. Quiet `@test-fast` recipes count as a test front door. When a
justfile imports recipes and the local file cannot establish that `test-fast`
is absent, the fact stays unknown. The reader does not execute recipes.

`lore hook checkout-rules` accepts native Claude Code SessionStart and
SubagentStart JSON. It emits a separate `additionalContext` block for the current
generation. Explore and Plan subagents produce empty output. A failure prints a
recovery line and exits successfully. The block names its generation and ends
with the lookup pointer. When the heading differs from the generation in the
home file, use the home file's generation in the lookup before a governed action.
The size check and runtime bound use 9,000 UTF-16 code units for a hook string.

## Rule-file homes

A harness that loads a directory of rule files, each with its own trigger, receives the
whole artifact as a partition, with no selection by facts. A directory
`instructions/homes/<home>/` holds `layout.toml` and the generated `rules/<name>.md`.
`agy` is the one such home.

The agy home also holds `plugin.json`, which makes the directory an agy plugin, and hq
links it into agy's plugin directory. agy 1.6.0 skips a symlinked rule file and a
symlinked rules directory but follows a symlinked plugin directory and loads the rule
files inside it with their triggers, so the files reach agy as a plugin's rules, never as
links in its rules directory. `agy plugin validate instructions/homes/agy` counts the
rule files agy would load.

agy's bundled customization guide states two limits: a rule file is cut at 24,000 bytes,
on a line boundary, and always-on and global rules share a budget of 20,000 tokens, past
which agy replaces rule files with their paths under a notice that they exceeded the
budget. With this corpus's text the budget came to about 60,000 bytes (59,225 were
inlined, 60,300 were not), so `always_on_limit` is a byte figure standing in for a token
budget: text that tokenises more densely can be replaced by its path below the ceiling.
A file with `trigger: always_on` is inlined within that budget. A file with
`trigger: model_decision` is never inlined: agy lists its path and `description`, and the
agent opens it when the description applies. A file in a rules directory with no front
matter is not loaded. The triggers, the byte figure and the symlink behaviour were
measured on that build with marker files. When the single global `AGENTS.md` and a
project's rules together passed the budget, agy replaced the global file; which of a
plugin's rule files it replaces first was not measured.

```toml
schema = 1
file_limit = 24000
always_on_limit = 44000

[[file]]
name = "01-decisions"
trigger = "always_on"
fragments = ["statements"]
rules = ["rule:fdd377…"]

[[file]]
name = "15-tests"
trigger = "model_decision"
description = "Read before running, writing or skipping tests or builds."
fragments = ["tests"]
```

| Field | Meaning |
| --- | --- |
| `file_limit` | The largest file the harness loads whole, in bytes, front matter included. |
| `always_on_limit` | The most the `always_on` files may total, in bytes: the harness's inline allowance less room for a project's own rules. |
| `name` | The output is `rules/<name>.md`. Lowercase letters, digits and hyphens. The harness lists files by path, so a numeric prefix orders them. |
| `trigger` | `always_on` or `model_decision`. |
| `description` | Required for `model_decision` and refused for `always_on`: the condition under which the agent reads the file. One line of two or more words that starts with a capital letter, holds only printable characters and no `": "` or `" #"`, so every YAML reader takes it unquoted as that string. |
| `fragments` | Manifest fragment ids. A generated fragment is placed only this way. |
| `rules` | Rule ids (`rule:<32 hex>`). |

A rule named under `rules` goes to that file. Every other rule goes to the file that names
its fragment, so a fragment can keep most of its rules in one file while a few are listed
elsewhere. Each file is the front matter followed by the artifact reduced to that file's
rules and generated blocks, in artifact order, under the headings above them. A generated
block closes the section above it, and a heading that holds none of a file's lines is left
out of that file.

The render refuses a rule or generated fragment that no file receives; a rule listed twice
or a fragment named twice; an id that is not in the manifest; a file that receives nothing;
a file over `file_limit`; `always_on` files over `always_on_limit`; and prose in the
artifact outside every rule and generated block, which no file could hold. A new rule in a
fragment that no file names therefore fails `lore context check` until the layout places it.

`lore context homes` writes each file and removes a tracked file the layout no longer
names. It writes nothing when `rules/` holds an entry git does not track, or when `rules/`
or an output file is a symlink. `lore context check` compares each file with a fresh
render and reports an entry the layout does not name. A directory under `instructions/homes/` without a layout is a
problem. Checks read the layout and the files from the same view as the corpus.

A rule that refers to "the rule above" or "below" can point into another file after the
split. When a project's own rules are large enough, agy can still replace an `always_on`
file with its path.
