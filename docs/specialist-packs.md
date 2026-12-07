# Specialist packs

Type: data model, guide; document types 1.

A **pack** groups sourced statements, open questions, domain skills, flows, transforms and tools in one store directory. Its Git tree ID identifies its content.

A **specialist** is a recipe with a role, pack pins and optional shared recipe includes. A consuming project can add private local files to its recipe.

A **build** records the seed, strategy, steps, reading notes and gaps behind a pack change. Its completing commit identifies the resulting revision.

**Delivery** starts with the loaded role, provenance and an index. A session pulls individual topics, skills, flows, transforms or tools when needed.

## Pack files

The store is a Git repository. Under `packs/<name>/` create:

- `PACK.toml` with `name` matching the directory, a nonempty `description` and `builds`, an array of build-directory names. Declare each skill or flow with a description under `[skills.<name>]` or `[flows.<name>]`. Declare typed callables under `[transforms.<name>]` and `[tools.<name>]` as described below. The checker refuses unknown top-level fields. Pack, skill, flow, type, callable and source names start with a lowercase letter and continue with lowercase letters, digits or hyphens.
- `sources.toml` with a table per source ID. Include a nonempty `kind`, `title` and the fields below. Source field values are strings. TOML local dates are also accepted and normalized to ISO dates.
- `knowledge/<topic>.md` for each topic. A pack can have zero topics.
- `skills/<name>/SKILL.md` and its supporting files. Skills can hold reference material and unordered checklists. The checker validates the declaration and file, while statement-level evidence checks apply to topics.
- `flows/<name>/` for each declared flow. A document is a flow when it tells the reader to do things in an order and says when to move on. Apply this rule at review. A flow replaces the skill it migrates and a pack cannot declare both under one name.
- `tools/<file>` for each callable. Its script must be executable on disk and in Git. Table descriptors live under `schemas/` and callable fixtures under `cases/<name>/`.
- `builds/<id>/BUILD.toml` and `builds/<id>/notes/<source-id>.md` for each source read. Pack trees support regular files and directories.

| Source kind | Required fields beyond title and kind |
| --- | --- |
| publication | At least one of `doi`, `pmid`, `isbn`, `preprint` |
| web | `url`, `read` (YYYY-MM-DD) |
| software | `package`, `version`, `document` |
| document | `origin`, `version` (date or version), `locator` |
| analysis | `project`, `date`, `summary`, `locator` (run-specific revision and path, or task ID) |
| statement | `who`, `date` |

## Typed callables

A transform claims that it reads only its inputs, script and declared runtime, writes only its outputs, makes no network calls, and reproduces the same bytes with the same inputs, parameters and versions. A tool declares which property it lacks. A declared effect tells the caller what could happen. Permission comes from the caller's session and the user.

For example, this transform reads a table with a pack-local schema and outputs the number of rows as text.

```toml
[types.samples]
description = "One row per sample."
format = "csv"
schema = "schemas/samples.json"

[types.summary]
description = "A decimal count followed by a newline."
format = "text"

[transforms.count]
description = "Count sample rows."
path = "tools/count"
needs = ["python3"]

[transforms.count.inputs.sheet]
type = "samples"

[transforms.count.outputs.rows]
type = "summary"
```

Type formats are `csv`, `tsv`, `json`, `text`, `file` and `directory`. Tables have a UTF-8 header and consistent row widths. Only tables take an optional schema. For example, a wide expression matrix can have its varying column names explained by its description. Each schema is a JSON Table Schema with `$schema` equal to `https://datapackage.org/profiles/2.0/tableschema.json`. The checker accepts `fields` with name, type (string, integer, number), optional description and constraints (required, unique, enum, minimum, maximum). It supports `fieldsMatch` (exact header order by default, or subset matched by name), `missingValues` and single or composite `primaryKey`. Unrecognized descriptor keys are errors.

Both kinds require a description, a relative executable path under `tools/`, and `needs`, an array of command names that may be empty. Optional `evidence` lists statement IDs from this pack. An input or output names a type and may describe its role. An input may set `optional = true`. Each `params.<name>` needs a description and a type (string, integer, number or boolean). A parameter without a default is required. Port and parameter names must be distinct, and `out` and `versions` are reserved.

A tool requires `reproducible` (boolean) and `effects` (array). Each effect has a kind (reads, writes or network), target and optional condition `when`. Nonempty effects require `repeat` set to `safe` or `unsafe` after a failure. An effect-free, reproducible operation belongs in transforms. Transforms refuse all three tool boundary keys. The typed sections are closed at each level. A historical pin containing a description/path-only tool will fail this checker; a pack without callable declarations remains valid.

A transform or tool that calls into external libraries declares each upstream call in order under `[[<kind>s.<name>.wraps]]` (a nonempty array of closed step tables). Each step requires `step` (a valid name unique within the callable and distinct from inputs, parameters, outputs, `out`, `versions` and `script`), `library` (a `software` source ID in `sources.toml`) and nonempty `call` (the qualified upstream entry point). Optional `takes` maps upstream argument names to inputs, parameters, outputs or earlier step names; optional `fixes` maps upstream argument names to nonempty literal strings (disjoint from `takes`; quote dotted argument names in TOML); optional `output` names a declared output written from that step's result. Every declared output must appear as some step's `output` or in its `takes`. When a tool declares `wraps`, each effect requires `by` set to a wiring step name or `script`; an unwrapped tool refuses `by`. A wrapped callable answers `<path> --versions` with one `<source-id> <version>` line per wrapped library (and any additional `software` sources whose installed versions govern behaviour).

Run the pinned executable with `--<input> PATH`, `--<param> VALUE` and `--out DIR`. Pass a boolean as `true` or `false`. The output directory must exist and be empty. On success it contains exactly the named outputs with extensions `.csv`, `.tsv`, `.json`, `.txt`, or no extension for file and directory. The example writes `rows.txt`. Callables validate inputs and parameters, keep stdout empty and report refusals on stderr with a nonzero status. Discard the output directory after a failed call.

### Cases and exercised evidence

Place a case in `cases/<callable>/<case>/`. Name each input by port and extension under `inputs/`. Supply explicit parameter values as keys in an optional `params.toml`. Provide exactly one outcome: all output files under `expected/` authored independently of the executable, a single-line `refuses` file naming a substring of the expected stderr, or (for tools only) an executable `check` file that asserts over the produced outputs. Transforms refuse `check` and require exact bytes in `expected/`. Both tool and transform cases are checked statically. A success case (`expected/` or `check`) must supply required inputs and parameters and conform to its declared types. A refusal may contain invalid inputs and mistyped scalar values. The CLI scalar forms are string, integer, number and boolean. Git must be able to represent every directory fixture, including expected output: include a file in every leaf directory.

Use `lore pack exercise DIR [NAME...]` on a trusted working pack to run selected callables or all callables by default. Each case gets fresh working, home and output directories, an explicit PATH, fixed locale and time zone. For a wrapped callable, exercise first runs `<path> --versions` and requires every reported line to name a `software` source in `sources.toml` whose declared `version` equals the installed version, covering every wrapped library. For an `expected/` case, success requires exact output names, kinds and bytes. For a tool `check` case, exercise verifies that `--out DIR` contains exactly the declared output names and valid typed values, then invokes `<check> --out DIR` in its own fresh working and home directories and requires exit status 0. A refusal requires a nonzero exit and the expected diagnostic. A callable needs at least one successful case (`expected/` or `check`) plus a pass on every case to receive evidence. Case execution exercises the supplied fixtures; the environment does not enforce confinement.

A callable can set `environment_recipe` to a regular pack-relative file such as a Dockerfile or lockfile. Its path and bytes contribute to that callable’s exercise digest. Lore reads the file as evidence and leaves provisioning to the pack user. A launcher using Docker can inspect the local image ID, run by that exact ID, and supply it to `pack exercise` with `--docker-image-id sha256:…`. Each emitted block then includes `docker_image_id`, the launcher's report of the image used. A local image ID alone does not locate a registry image or attest to isolation. Recipe references and image IDs are independently optional, including in historical builds.

Copy the emitted TOML into the listed build that ran the cases and explain how its expectations were produced. For example:

```toml
[exercised.count]
digest = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
runtime = ["Python 3.13.1"]
```

For a wrapped callable, the emitted block also includes `versions = { <source-id> = "<version>", ... }` recording the verified `--versions` output.

The digest is the lowercase SHA-256 of UTF-8 JSON with sorted keys, compact separators, unescaped Unicode and no trailing newline. Its object contains `kind`, `name`, `declaration` (the raw callable table), `types` (each referenced name mapped to its raw type table), and `files` (pairs of pack-relative path and lowercase SHA-256 of raw bytes, sorted by path). When `wraps` is declared, the object also includes `libraries` mapping each wrapped library's source ID to its canonical `id`, `kind`, `title` and `fields`; unwrapped callables omit `libraries`. File coverage includes the executable, referenced schemas and all files in this callable's case tree (including any `check` scripts). TOML nonfinite defaults take the JSON form `{"$float":"inf"}`, `{"$float":"-inf"}` or `{"$float":"nan"}` in this encoding. Array order is significant. Paths below directory-valued ports are included recursively; Git preserves only directories containing files. Changing a covered input makes the mark stale. Build metadata and unrelated files are outside the digest. A listed build matching the current digest, runtime count, current `sources.toml` versions for every entry in `versions` (when wrapped) and a current success case marks the callable exercised; otherwise it loads as declared. Checking and loading never invoke a pack script.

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

Check a working pack with `lore pack check DIR`. Success prints a freshness line per flow and a status line per callable. For review, start with a valid sourced statement and run `lore pack digest DIR STATEMENT_ID`. Write the returned digest and review marks together. After an edit invalidates an old mark, return the statement to sourced before reviewing it again.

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

A flow cites statements in an Evidence list: `Evidence: ` followed by comma-separated backticked statement IDs on one line, for example ``Evidence: `wid-meas-001`, `wid-meas-002`.`` For a working pack and a pinned commit alike, the checker resolves every listed ID in the flow's fragments (the files the inputs digest covers) against the pack's topics and reports each one no topic defines as `<path>:<line>: unknown statement <id>`. Only these lists are citations: other backticked text in a fragment, the rendered skill and files under `steps/` are not checked. A passing build record does not excuse an unresolved citation.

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

Includes contribute their packs transitively. Equal names and tree IDs deduplicate to the first pin. Different trees for the same name, duplicate skill, flow or callable names across packs, and cycles refuse the load. Semantic disagreements between statements are outside these checks.

## Load and pull

Run `lore specialist load NAME` in the consuming project for a local recipe. Use `--at REV` for a shared recipe, including `--at HEAD` for the committed head. The store comes from the registered project named `packs`, or from `--store PATH`.

The header identifies the specialist, resolution, pin scope, each pack's commit and tree ID, and each local path with its SHA-256. Included specialist names and commits follow. The body contains the loaded role, local file text when present, and an index with topic counts by check, exercise and source kind. One statement counts once under each distinct kind it cites. The index also lists the declared skills, flows, transforms and tools.

Use the printed `lore specialist show NAME --resolution ID` command with its revision and store arguments and exactly one of `--topic PACK/TOPIC`, `--skill PACK/SKILL`, `--flow PACK/FLOW`, `--transform PACK/NAME` or `--tool PACK/NAME`. A changed resolution requires a new load. The resolution ID hashes compact sorted-key JSON with name, recipe (SHA-256 of its bytes), shared_at (commit or null), includes (name/commit pairs in first-seen order) and packs (name/tree pairs sorted by name). Local files come from the working tree on each load. Their separate digests identify the bytes read.

A topic pull prints headings, statement IDs, references, check and exercise marks, and questions in document order. A skill pull prints its instructions and identifies its supporting files. A flow pull prints its rendered skill and lists pinned files, including the fragments to read on entry. A callable pull prints its pinned executable path, usage, typed inputs and outputs, parameters, requirements, wrapped calls (with each library's package and version when present), evidence and status. The printed invocation includes declared parameter defaults with the same argument spelling that exercise uses. A tool also describes its effects (with `by` attribution when wrapped), reproducibility and repeat safety. These file pulls use a whole-pack export keyed by tree ID under the XDG cache directory's `lore/packs/` (default `~/.cache/lore/packs/`). Before reuse the loader checks paths, Git blob IDs and executable bits against the pin. It replaces mismatched exports and reports the replacement on stderr.

