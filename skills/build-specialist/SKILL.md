---
name: build-specialist
description: Use when asked to build or deepen a specialist or domain pack from a prompt and sources.
---

# Build a specialist pack

Read the exclusion list first. Stop if this session has already read an excluded input. Run from the pack store checkout with a seed (verbatim prompt and sources of any kind), a build ID of the form `<date>-<slug>`, and a named strategy. Record an empty exclusion list explicitly. Resolve the lore checkout with `tasks resolve lore --json` and use its `bin/lore` by explicit path. Read its `docs/specialist-packs.md` for the file formats.

Keep seed files and fetched full text in the build task's host-local scratch directory, `$WORK_ROOT/packs/<task-id>/`. Write one reading note per source in your own words. Quote at most one sentence where the wording matters. Leave figures and tables in the source.

## Quick pass

Spend about 10–20 minutes. Read the seed, expand it by search, and enter the sources in sources.toml. Draft topics covering data types, methods and assumptions, quality assessment, open databases and datasets, free tools, best practices, and open questions. Cite every statement and use `{check: sourced}`. End with a gap list. List this build in PACK.toml, write BUILD.toml and the reading notes, then run `lore pack check DIR` against the exact pack being committed. Correct any diagnostics, recheck and commit.

## Deep build

File one task per gap in the pack store's project. Independent slices may run in parallel. Each slice updates the pack and reading notes and runs the checker before committing. Coordinate edits to shared pack files.

A fresh session or subagent that did not write a statement verifies it against the source itself, using the scratch copy or fetching it again. A reading note alone cannot establish review. For a confirmed statement compute `lore pack digest DIR STATEMENT_ID` while it is sourced, then set `check: reviewed`, `by`, `date` and `digest`. Correct or remove unconfirmed statements and record which changed. If every cited source is an analysis or a person's statement, refer it to a person to confirm against the analysis record or with its speaker. Record that reviewer as `by: person:<name>`. Run the checker on the completed pack.

## Adding or changing a flow

When a document prescribes an order and says when to advance, declare it under `[flows.<name>]` with a description. Keep the flow in `flows/<name>/` and remove the skill it replaces. Resolve the flows checkout with `tasks resolve flows --json`. Read its `docs/flow-format.md` and invoke its `bin/flow-graph` by explicit path. Run `skill --flow DIR`, then `check --flow DIR` against the resulting directory. Stop on failure.

Stage the checked flow directory, including deletions. From the store root, read its tree ID with `git rev-parse "$(git write-tree):packs/<pack>/flows/<name>"`. Record that ID as `passed_tree` under `[flow_checks.<name>]` in this build’s `BUILD.toml`. Run `lore pack check DIR` on the pack. Any later change to the flow requires a new check of the exact candidate tree.

## Adding or changing a callable

Declare pack-local input and output types in `PACK.toml`. Use a transform for a script that claims confinement and reproducibility. Declare a tool’s effects, reproducibility and retry safety as the format requires. Give each script named input and parameter flags and write its declared outputs under `--out DIR`. When a callable calls external libraries, declare each wrapped step under `wraps` citing a `software` source, attribute every tool effect with `by` (a step name or `script`), and answer `<path> --versions` with `<source-id> <version>` lines for every wrapped library (plus any internal `software` sources whose versions govern behaviour).

Write cases under `cases/<name>/<case>/`. For a transform, include at least one successful case with expected output bytes under `expected/` written by hand or calculated independently. For a tool whose outputs cannot be compared byte-for-byte, provide an executable `check` file invoked as `<check> --out DIR` (exit 0 on pass) asserting independently authored expectations over the outputs. Add refusal cases with a single-line `refuses` file naming expected stderr text for invalid inputs. Record how you derived the expectations in a build step.

Run `lore pack exercise DIR NAME` with the declared commands on PATH (check tool effects before exercising a tool). For a wrapped callable, exercise verifies `<path> --versions` against `sources.toml` before running cases. If it succeeds, copy the emitted `[exercised.<name>]` block into the listed build’s `BUILD.toml`. Run `lore pack check DIR` and confirm the callable is marked `exercised`. The static check reads the declarations and evidence without executing pack code.

## Build record

Record the strategy, preceding store commit (or `none` for the first build), exclusions and whether they were kept, gaps and source IDs read. The seed table holds the original prompt and source identifiers. Each step names the work, session, model, start and end times. Put reading notes beside the record under `notes/<source-id>.md`. The completing commit identifies the resulting revision.

Keep build content in the store and its task scratch. Never commit full text, mark your own statements reviewed, or add a statement without a resolving source.

