# Specialist packs

Type: data model, guide; document types 1.

A **pack** groups sourced statements, open questions, domain skills, flows and tools in one store directory. Its Git tree ID identifies its content.

A **specialist** is a recipe with a role, pack pins and optional shared recipe includes. A consuming project can add private local files to its recipe.

A **build** records the seed, strategy, steps, reading notes and gaps behind a pack change. Its completing commit identifies the resulting revision.

**Delivery** starts with the loaded role, provenance and an index. A session pulls individual topics, skills, flows or tools when needed.

## Pack files

The store is a Git repository. Under `packs/<name>/` create:

- `PACK.toml` with `name` matching the directory, a nonempty `description` and `builds`, an array of build-directory names. Declare each skill or flow with a description under `[skills.<name>]` or `[flows.<name>]`. Declare each tool with a description and a relative file path under `tools/` in `[tools.<name>]`. The checker refuses unknown top-level fields. Pack, skill, flow, tool and source names start with a lowercase letter and continue with lowercase letters, digits or hyphens.
- `sources.toml` with a table per source ID. Include a nonempty `kind`, `title` and the fields below. Source field values are strings. TOML local dates are also accepted and normalized to ISO dates.
- `knowledge/<topic>.md` for each topic. A pack can have zero topics.
- `skills/<name>/SKILL.md` and its supporting files. Skills can hold reference material and unordered checklists. The checker validates the declaration and file, while statement-level evidence checks apply to topics.
- `flows/<name>/` for each declared flow. A document is a flow when it tells the reader to do things in an order and says when to move on. Apply this rule at review. A flow replaces the skill it migrates and a pack cannot declare both under one name.
- `tools/<file>` for each declared tool. Preserve the executable bit on runnable files.
- `builds/<id>/BUILD.toml` and `builds/<id>/notes/<source-id>.md` for each source read. Pack trees support regular files and directories.

| Source kind | Required fields beyond title and kind |
| --- | --- |
| publication | At least one of `doi`, `pmid`, `isbn`, `preprint` |
| web | `url`, `read` (YYYY-MM-DD) |
| software | `package`, `version`, `document` |
| document | `origin`, `version` (date or version), `locator` |
| analysis | `project`, `date`, `summary`, `locator` (run-specific revision and path, or task ID) |
| statement | `who`, `date` |

## Topic grammar and review

The first nonblank line is a level-one title. Follow it with subheadings, statements and open questions. Indent continuation lines. The parser rejects free paragraphs and nested lists. A minimal topic looks like this:

```markdown
# Measuring widgets

## Width

- `width-1` Measure at the flange. [src: gauge-manual ch.2] {check: sourced}
- ? Which gauge fits the smaller flange?
```

A statement ID is unique across the pack. Separate source references with semicolons. An optional locator follows its source ID after a space. Only the trailing reference and mark blocks delimit the statement. Separate marks with semicolons. An `exercised: run-a, run-b` mark cites one or more analysis sources and works with either check value.

A reviewed statement adds `check: reviewed; by: person:<name>; date: YYYY-MM-DD; digest: <64 lowercase hex>`. An independent agent can be identified by `harness/model`. When all cited evidence is an analysis or a personal statement, a person must confirm it. Record each open question with `- ?`. Questions have no evidence requirement and are counted separately.

Check a working pack with `lore pack check DIR`. Success prints one freshness line per flow and is silent for a pack without flows. For review, start with a valid sourced statement and run `lore pack digest DIR STATEMENT_ID`. Write the returned digest and review marks together. After an edit invalidates an old mark, return the statement to sourced before reviewing it again.

The digest is SHA-256 over UTF-8 lines joined by LF with no trailing LF. The first two lines are statement text and reference-block content, each trimmed with whitespace runs collapsed to one space. Each remaining line describes a distinct cited source in sorted ID order. Serialize `id`, `kind`, `title` and the remaining `fields` dictionary as sorted-key JSON with compact separators and unescaped Unicode. Editing the evidence entry under an unchanged ID invalidates the review.

## Build record

`BUILD.toml` requires strategy and before (strings), exclusions, gaps and read (arrays of strings), and exclusions_kept (boolean). Use the preceding full store commit for before, or the string `none` for the first build. In `[seed]`, record the original prompt and an array of source identifiers. Each `[[steps]]` records what, session, model, start and end as strings. Every read entry resolves to a source and its adjacent reading note. Exclusions rely on the build session's conduct and recorded account.

### Flow checks

For each flow added or changed, run the flows checkout’s `bin/flow-graph skill --flow DIR` to render `SKILL.md`, then `bin/flow-graph check --flow DIR`. Only a passing check establishes validity. Stage the entire flow directory in Git. From the store root, `git rev-parse "$(git write-tree):packs/<pack>/flows/<name>"` gives its tree ID. In this build’s `BUILD.toml`, record the pass for those exact bytes and modes. For example:

```toml
[flow_checks.inspect]
passed_tree = "0123456789abcdef0123456789abcdef01234567"
```

Lore reads the flow directory and requires `flow.json` to name the declared flow. It verifies the version 1 stamp directly after the frontmatter in `SKILL.md`. The inputs digest covers the sorted paths and bytes of every file except the rendered skill and files under `steps/`. The body digest covers the rendered skill with only the stamp line removed. The output `flow inspect: fresh` reports render freshness. Lore does not invoke the renderer or validator. For both a working pack and a pinned commit it requires a listed build to record a pass for the current flow tree, including the rendered skill, step records and file modes. Historical records stay with their builds.

## Recipes and resolution

Store shared recipes in `specialists/<name>.toml`. Local recipes use the same path at the consuming project's Git top level. Both require a matching name, description, nonempty role and at least one pack or include.

```toml
name = "widget-analyst"
description = "Check local widget measurements"
role = "Check the measurements against the project's tolerances."
local = ["docs/tolerances.md"]

[[include]]
specialist = "widgets"
rev = "0123456789abcdef0123456789abcdef01234567"
```

A `[[packs]]` entry uses `name` and `rev`. Each written revision is a full lowercase 40-digit commit ID. A local recipe requires every revision. A shared recipe inherits its own commit wherever a revision is omitted, including nested includes. Only the loaded recipe contributes its role. Shared recipes cannot declare local files. Each local file must be a regular UTF-8 file inside the consuming project.

Includes contribute their packs transitively. Equal names and tree IDs deduplicate to the first pin. Different trees for the same name, duplicate skill, flow or tool names across packs, and cycles refuse the load. Semantic disagreements between statements are outside these checks.

## Load and pull

Run `lore specialist load NAME` in the consuming project for a local recipe. Use `--at REV` for a shared recipe, including `--at HEAD` for the committed head. The store comes from the registered project named `packs`, or from `--store PATH`.

The header identifies the specialist, resolution, pin scope, each pack's commit and tree ID, and each local path with its SHA-256. Included specialist names and commits follow. The body contains the loaded role, local file text when present, and an index with topic counts by check, exercise and source kind. One statement counts once under each distinct kind it cites. The index also lists the declared skills, flows and tools.

Use the printed `lore specialist show NAME --resolution ID` command with its revision and store arguments and exactly one of `--topic PACK/TOPIC`, `--skill PACK/SKILL`, `--flow PACK/FLOW` or `--tool PACK/TOOL`. A changed resolution requires a new load. The resolution ID hashes compact sorted-key JSON with name, recipe (SHA-256 of its bytes), shared_at (commit or null), includes (name/commit pairs in first-seen order) and packs (name/tree pairs sorted by name). Local files come from the working tree on each load. Their separate digests identify the bytes read.

A topic pull prints headings, statement IDs, references, check and exercise marks, and questions in document order. A skill pull prints its instructions and identifies its supporting files. A flow pull prints its rendered skill and lists pinned files, including the fragments to read on entry. A tool pull prints its path. These file pulls use a whole-pack export keyed by tree ID under the XDG cache directory's `lore/packs/` (default `~/.cache/lore/packs/`). Before reuse the loader checks paths, Git blob IDs and executable bits against the pin. It replaces mismatched exports and reports the replacement on stderr.

