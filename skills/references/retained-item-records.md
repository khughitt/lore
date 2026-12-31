# Retained item records

Type: guide, data model; document types 1.

Start with the [retained-item card](retained-item-card.md) for routine accounting
and read-only inspection. Use the sections below for the cases it routes here.
Retention 1 is the current writer version. Preserve historical notes as written.

Tasks owns the CLI, request, receipt and retry contracts. Resolve its registered
checkout with `tasks resolve tasks --json` and read `docs/retention.md` or
`docs/attachments.md` there as indicated below. The installed tasks skill's
Retained-state queries section describes those queries. This guide covers custody,
manual recording and recovery. Git removal, process, privacy and publication rules
continue to apply.

- [Record and verify items](#record-an-item), including [unknown observations](#unknown-observations)
  and [containers and manifests](#containers-and-manifests)
- [Place artifacts](#artifact-placement) and [handle attachment refusals](#attachment-layout-refusal)
- [Publish or recover a multipart manifest](#multipart-manifests)
- [Write or recover an exact checkpoint](#exact-checkpoint-and-recovery)
- [Assign ownership and release or transfer items](#who-acts-after-done)
- [Check the Retention 1 contract](#retention-1-contract-active-writer-version)
- [Set up or resume an execution workspace](#execution-workspaces-active-placement)

## Record an item

Use `tasks retained checkpoint` for supported automated accounting. For a manual
record, append one complete `retained: <json>` note per new or changed identity.

| Field | Meaning |
| --- | --- |
| `version` | Integer `1` on every new object. |
| `host` | Host named by the observation. |
| `kind` | `worktree`, `scratch` or `evidence`. |
| `path` | Same-project worktrees use main-checkout-relative `.worktrees/…`. Foreign worktrees use an absolute path on the named host. For scratch and evidence prefer literal `$WORK_ROOT/…` on declared storage, otherwise use an absolute path on that host. |
| `state` | `kept` or `released`. |
| `verification` | `verified` or `unknown`, dated to the last recorded observation. |
| `purpose` | Concrete remaining use or verified disposition. |
| `next_owner` | `task:<full-id>` of an open task, `user` with `handoff`, or `session:<stamped-identity>` in the [integration window](#who-acts-after-done). Released items use `none`. |
| `cleanup_trigger` | Observable event that prompts a disposition check. Released items use `none`. |

User handoffs name the existing agreement by note timestamp or another durable
reference and specify the user's next action. Verified kept evidence files name
their exact `sha256`. Verified kept scratch and evidence directories name the
`manifest` file path and that file's `sha256`. Worktrees carry Git and ignored-file
observations under the Git rules, with no content digest.

Resolve literal `$WORK_ROOT/` only against the named host's declared storage,
including in `manifest`. Keep the path spelling stable. Within a task,
`(host, kind, path)` identifies an item. To change an alias, verify both paths
locate the same item, write the new kept identity, then release the old alias.
Later notes supersede earlier notes without rewriting them.

### Changed observations

At park, done or disposal inspect the complete known local retained set. If a
delegated check supplies evidence, name its observer. Record a full successor
when purpose, owner, trigger, verification/action, digest, manifest, identity or
disposition changes. Compare parsed fields with the immediate predecessor, even
when an item changes back to an older state. Date unchanged fields through the
fresh host checkpoint and keep other hosts' observations intact.

Before an intended replacement, preserve the prior exact bytes and locators.
Verify and preserve the replacement, then record its new digest. Verify bytes
for checkpoints, transfers, canonical reuse, frozen input and disposal. Metadata
can guide inspection but cannot establish integrity. A recorded observation,
including a release, is dated evidence. Fresh inspection establishes current state.

### Unknown observations

An absent, malformed or conflicting state blocks reliance or disposal. A later
malformed note blocks any predecessor it could supersede. If identity is
unavailable, mark the affected host scope incomplete, or the whole task when
the host is unknown. Correct against the exact bad source and keep diagnostics.

Observed inaccessibility, missing bytes or mismatches, including newly learned
remote failures, get `kept`/`unknown` with a concrete `verification_action`
naming the problem and what the next owner must check. Set current `sha256` to
JSON `null` for files and directories, and a directory's `manifest` to its last
located path or `null` when unavailable. Unknown worktrees carry no digest.
Preserve last-known hashes and mismatch diagnostics in history. An unverifiable
replacement or unavailable predecessor stays unknown. Unchanged uncertainty
needs no duplicate record. Omit the action when a verified successor resolves it.

For shell quoting, use one argument or one complete line on stdin. A quoted
heredoc preserves literal tokens and apostrophes.

```sh
tasks note "$TASK_ID" --stdin --stamp <<'EOF'
retained: {"version":1,"host":"host-a","kind":"worktree","path":".worktrees/example","state":"kept","verification":"verified","purpose":"Preserve the approval candidate","next_owner":"task:lore-b1044d","cleanup_trigger":"After integration, check the worktree for removal"}
EOF
```

## Artifact placement

Put intent, scope, acceptance and named references in the task body. Keep
decisions, changed facts, required review and attachment entries, checkpoint
summaries and next actions in notes. Place detailed inventories, logs and reports
outside note text.

| Artifact | Destination |
| --- | --- |
| Small immutable evidence | `tasks attach` with a new name per version. Reference it as `files:<name>` and verify the ledger, bytes and applicable checks. |
| Evolving operational report, ledger, receipt or handoff | Use the authorized document home below or persistent task storage with a durable, permitted pointer. Give the document a purpose, owner, status and evidence links. Specs and plans follow the profile. |
| Large, mutable or layout-refused raw evidence | Persistent task storage with location, hash and owner discoverable from the task. Add an accessible summary or labelled derivative where permitted. |
| Current reusable contract | The owning project's reference documentation, written as current behavior and typed under its adopted standard. |

Check location and privacy before choosing a records or overlay path. Keep
existing documents and prescribed destinations, including fixed report and
ledger pairs. The usual authorized home is `docs/notes/`. Only where the
project's own guidance outside generated regions says “Private working documents follow ops working-documents version 1.”
use `docs/process/` for new standalone task documents in private records.
Follow the installed tasks skill's `references.md` for dated names, ownership
and exact output declarations before writing. Follow its `commits.md` for the
committer's check and task evidence before each affected commit.
Keep typed reviews in `review record` attachments and other required workspace
reports in their workspaces. A review outside both that names a task is attached
to that task. It uses the document route only where that project's guidance or a
skill prescribes a dated document, and is then linked on the task with `--ref`.

A named reference navigates to the current document. Pin exact historical review
and checkpoint versions separately. Reference kinds are descriptive and confer
no permission, cap or layout exemption. For cross-project evidence, cite the
owner's task and use its document inventory. File separate tasks for independent
outcomes, owners, dependencies, approvals or retention lifetimes.

Personal in-tree projects can follow their existing records convention. For
work/external projects, use authorized private records or persistent task storage.
Operational content in a code repository needs its own authorization, including
when design-document commits are allowed. If no durable pointer is permitted,
resolve placement before publishing. Ignored worktree copies alone are temporary.

## Containers and manifests

Record scratch creation immediately with host, path, purpose and open task
owner. Mark the contents mutable and pending checkpoint. Keep canonical
multi-session inputs under declared `$WORK_ROOT`. Ask for a location if absent.
Use tmpfs for per-run copies. On resume, verify the specific canonical inputs
before relying on them.

A directory record covers new fully inventoried members that share its purpose,
owner and cleanup trigger. Keep independent records for existing identities and
for members with different terms, uncertainty or disposition, including raw
evidence kept after a layout refusal. Their bytes still appear in the enclosing
manifest. Independent custody takes precedence over inherited terms.

For mutable directories, inventory and checkpoint at real park, done or
disposal boundaries. Between checkpoints, changed contents make the earlier
checkpoint historical. Record creation and changes of owner, purpose, disposition
or observed uncertainty when they occur. Keep frozen-input, replacement and
attachment checks at their own boundaries. A child accounts for its own items.
A container with a recorded open parent owner remains that parent's responsibility.

[Manifest 1](retention-v1-manifest.schema.json) is
`{"version":1,"entries":[...]}`. Entries have a unique normalized relative
`path` and a `type` of `file` with `sha256`, `directory`, or `symlink` with
a literal `target`. Include hidden files and empty directories. Record symlink
targets without traversal. Paths exclude absolute or drive prefixes, backslashes
and empty, dot or dot-dot components. Reject duplicate paths, special files,
unreadable or unstable entries and incomplete enumeration. Sort by path and hash
the exact saved UTF-8 bytes. Complete coverage and unique paths require semantic
checks beyond schema validation. Incomplete containers stay unknown. Independently
verified items can retain their own observations.

Keep each exact manifest version and its payloads recoverable for as long as the
checkpoint needs them. Preserve old members before changing or removing them.
Use distinct immutable paths for review reports and bind them to a round,
reviewer and input revision in the ledger. A manifest alone cannot recover a lost
member. Reuse an unchanged manifest. Keep checkpoint metadata outside its
inventoried container, preferably as an immutable attachment. When attachment is
unavailable, keep an immutable off-tree file outside the container with its
own evidence record. If the whole task directory is already inventoried, use an
attachment or an authorized off-container location. A refusal leaves accounting
incomplete when no such location is available.

A separate stable evidence subdirectory can reduce churn for its own manifest.
Its inventoried parent still includes every member and requires complete hashing
at each changed checkpoint. Existing identities and workspace placements require
an explicit reviewed migration before changing coverage.

### Inspect retained evidence without changing it

Keep the database, sidecars and directory contents unchanged during inspection.
For a stable SQLite database without a non-empty WAL, open a URI such as
`sqlite3 'file:<path>?immutable=1'` (use `uri=True` with Python's `sqlite3.connect`).
`-readonly` and `mode=ro` can still create `-wal` and `-shm`. If a non-empty WAL
exists, an immutable read can omit its committed transactions. Copy the stable
database and its WAL together to scratch outside the
retained container and open the copy so committed WAL transactions are visible.
Use the copy route whenever ordinary SQLite access is needed, carrying any
existing WAL with the database.
[SQLite WAL guidance](https://sqlite.org/wal.html#read_only_databases)

## Multipart manifests

Use the Tasks `docs/retention.md` Checkpoint contract for native
`tasks retained checkpoint` and `transfer`. They can publish and reconstruct
multipart Manifest 1 under the canonical logical
`<records>/tasks/files/<id>/retained-manifest-<sha256>.json` locator.
Admission depends on declared validators and the whole, part-count and catalog
limits of the project receiving the attachment.

Declaring `[attachments] multipart_validators` in the project's `tasks/.config.toml`
is a reviewed project-configuration decision. A task's execution authority alone
does not grant it. An absent key refuses admission. `[]` explicitly declares no
additional whole-document validators. See Tasks `docs/attachments.md`,
“Multipart validators”, and the approved
`docs/specs/2026-11-03-multipart-attachments-design.md` §4.5 in Tasks records.

If admission refuses with `multipart_validators_undeclared` or an exceeded limit,
and no lifecycle operation is pending, use the off-container fallback when
config changes are outside the task's authority. Keep the immutable Manifest 1
file outside the inventoried container with its explicit evidence record. Check
the schema and complete filesystem coverage, record the refusal, and claim no
published checkpoint from the copy alone. Keep any needed raw payloads.
Resolve pending, validation or publication failures under the owning Tasks
contract before attempting a different route.

### Manual multipart attachment and export

Use one whole UTF-8 source with `tasks attach <id> <path> --multipart` or
`tasks attach <id> - --name <name>.json --multipart`. Use a distinct logical name
per version. Preserve the normal content, layout and publication gates, and
validate Manifest 1 and full coverage in addition to built-in checks. Use only
the shipped splitting route. Keep the existing prohibitions on manual splitting,
compression, cap increases and relabelling to evade checks.

Read `publication.state` even on exit 0. For `published`, record task, logical
`files:<name>`, byte count, whole SHA-256, full publication commit and returned
validation. Confirm the declaration and digest with `tasks show`. For `local`,
follow `cause` and `next`, then verify the named publication with
`tasks export <id> <name> --at <commit> --verify`. Check integrity and
`validation.passed` and keep that result. A working-tree export cannot prove
publication.

Recover with `tasks export <id> <name> --at <commit> -o <destination>`. Compare
with the pinned whole-file SHA-256. Export runs current validators only with
`--verify`. For a manual item record use the actual inspected manifest file in
`manifest`, outside the container. Separately record the pinned logical
locator and export command. Identify the whole manifest by its verified digest.
A disposable materialization may be removed once exact durable reconstruction
is verified. Reconstruct it before reusing the record. Once the bytes are
preserved, complete checkpoint verification and confirm ownership.

## Exact checkpoint and recovery

When verified dispositions leave no kept items on any host, use a plain closeout
note. When only a different host has kept items, name its last checkpoint and
needed verification without writing an empty local checkpoint.

Use `tasks retained checkpoint` for supported automated accounting. Tasks owns
input requests, operation envelopes, publication and retries in `docs/retention.md`.
Only the lifecycle command writes machine operation and checkpoint notes.
`accounted_unknown` records completed accounting with unresolved item observations.
The command never parks or closes a task. A completed retry returns historical
publication evidence. A fresh observation needs fresh bases and inspection.

### Manual checkpoint

Use this route where automation is unsupported or gave a clean admission refusal
before durable intent. Resolve pending reservations and publication failures
through the original operation or reconciliation.

1. Inspect the local retained set and preserve changed payloads and manifests.
   Write changed objects in input order with `tasks note <id> --stdin --stamp`,
   one complete note per line. Whole-second timestamps can repeat; use ordinal
   position in the pinned record. Batch the changed objects separately from the
   checkpoint that cites their resulting commit.
2. Verify the exact published basis after changes. With `[git] commit = true`
   use the last successful auto-commit, or the existing committed state if nothing
   changed. Check landed bytes on a commit warning. Without auto-commit, use
   the task's ordinary record-commit route. Check `git log <basis>..HEAD -- <task path>`
   and any uncommitted task/evidence changes. If item state or referenced evidence
   changed, inspect again and use the new basis. Unrelated notes do not invalidate
   it. Keep the claim and coordinate writers. Unstable files stay unknown.
3. Append one stamped `retention checkpoint:` note for the inspected host, then
   park or close. Check the saved note and warnings. Use observed session attribution
   from the stamp, or record it as unknown. Include UTC observation time, host,
   exact basis, kept verified/unknown and released identity counts, changed count,
   recheck result and next actions. Counts refer to explicit identities. Keep
   diagnostic detail in linked evidence.

```text
retention checkpoint: observed <UTC> on <host>; basis <record repository> <full commit>:<task path>; retained by <branch ref>; this host: kept verified 2, kept unknown 1, released 0; changed 1. Rechecked all kept/verified items on this host. Kept/unknown items retain the actions in their basis records. Next: verify the inaccessible copy before reuse.
```

A Git basis names the task project prefix, its `tasks where` layout and the
records path relative to its Git root (`.` for in-tree), full commit and
repository-relative task file. Resolve through the project's registry pairing.
Use the overlay's Git repository for linked projects, the records repository for
detached records, and the recorded worktree for in-tree tasks.
Explicitly verify and record a changed locator when pairing or layout moves.
For non-Git records, use a permitted immutable attached inventory snapshot with
source note order/stamps, snapshot name and SHA-256. Without either basis:

```text
retention checkpoint: incomplete; observed <UTC> on <host>; basis unavailable: <reason>; Next: <concrete recovery action>.
```

Park with that action. Keep cleanup blocker classification in a separate ordinary
note. Consumers treat manual prose as opaque dated evidence until its exact basis
is validated.

### Recovery and reachability

Recover the latest checkpoint for the item's host. Retrieve the exact basis,
replay retained notes in order and resolve identities, inherited terms and
exceptions. A later item note changes recorded intent without proving a complete
observation. Without a host checkpoint, keep dated item observations and report
full-set freshness unknown. Uncommitted or interrupted writes and historical
checkpoints cannot prove a fresh inventory.

Retrieve every pinned manifest and required member version and confirm hashes.
For documents use repository, commit, path and byte hash. For attachments use task,
exact name and byte hash. Missing history, detached evidence, missing raw bytes
or mismatches are explicit recovery failures. Verify exact bytes and live ledger
before reusing an interrupted attach. Retry an unnoted attach through its
supported route. Changed records without a checkpoint still record observations.
On resume inspect afresh before checkpointing, including when a previous attempt
stopped between checkpoint and park.

Keep the basis reachable from a recorded named branch, including the single
branch for shared records. Before deleting a feature branch, verify ancestry
from the default branch or record and retain a verified surviving ref. Before
any history rewrite or abandonment would remove reachability, preserve the
basis and its artifacts on a named preservation branch or equivalent immutable
snapshot. Record repository, ref, protected commit, open task owner and observable
trigger in an ordinary task note. A branch is not an item kind.
After a rewrite, fresh reliance needs a new checkpoint as well as preservation
of the old one. Reflogs and unreachable objects do not provide durable
reachability. Lost bases stay unknown; today's bytes cannot replace them.

A migration or history externalization needs separate review and authorization.
Preserve exact notes, provenance, protected attachments, lifecycle entries and
checkpoint bases, including across retries and concurrent writes. Do not bulk
backfill historical state.

## Who acts after done

At park, the current open task may remain next owner; name its next action.
Keep tasks open across an activation/merge approval gate so they can continue
owning their worktree if approval is delayed or declined.

For immediate integration after approval, the closing session may own only
items it will dispose of before its current turn ends. Use the exact identity
from either the `started`/`resumed` note this session just wrote through
`tasks start`, or a fresh note this session creates:

```sh
tasks note <id> 'Identify the current integration owner' --stamp
tasks show <id>
```

Copy that note's `harness_session` verbatim after `session:`. A stamp
`codex:<thread-id>` becomes `session:codex:<thread-id>`; a stamp
`claude-code:<uuid>` becomes `session:claude-code:<uuid>`. Do not strip or repeat
the existing harness prefix, use a model name, concatenate raw environment
variables or choose a historical note by guesswork. `harness_session_source`
explains where tasks found the identity; it is not another owner string.
If this session's just-written note cannot be identified, emit a fresh stamp.
If no current stamp can be established, use an open follow-up or agreed user
handoff instead of inventing a session identity.

Record session ownership before done, with the trigger authorized integration
and checked removal. Commit done on the branch before merge. Once an authorized
merge brings the closed record into main, run the existing removal checks,
remove the item, then write its verified released note on the task's main-checkout
record. Closed records may receive lifecycle notes without reopening implementation.
This window grants no new merge, activation or removal permission.

Any item still retained before park or the closing session's final report needs
an open follow-up task or an already agreed user handoff. A stopped or blocked
post-done integration ends the window: supersede session ownership before yielding.
When no handoff exists, file the smallest follow-up beside the closing task and
link both records; do not create an open child that prevents completion or silently
assign the user. A closed task cannot be its own actor. If interrupted before
handoff, the session record remains an unresolved blocker, never assumed cleanup.

A cleanup trigger is a reason to reassess, not deletion permission. Done, merged
ancestry, expired dates or missing notes alone prove neither finished work nor
expendable evidence. The next owner refreshes or releases the record when its
trigger occurs, even if the original task is closed.

## Release, move or transfer

Independently recorded items require their own disposition. One common container
release may cover inherited members at its exact pinned manifest, naming exceptions;
unresolved independent items block parent removal. Only a verified disposition may
have `state: "released"`. Retain the identity,
set `verification: "verified"`, describe what actually happened in `purpose`
(removed, attached under a named attachment, transferred to a named task, or
verified alias replacement), and set `next_owner` and `cleanup_trigger` to
`"none"`. No new hash is needed; old evidence remains in history.

A moved item gets a verified kept record at its destination before releasing
the old identity. A transfer releases the sending task's record only after the
receiving task contains the kept record. Attaching a derivative does not release
the raw source, and attaching raw bytes does not mean an off-tree copy was removed.
Release the identity of the copy that actually went away; otherwise it stays kept.

### Transfer and interruption

Ownership transfer and physical relocation are separate. Use Tasks' native
transfer and reconciliation where supported. Coordinate a single writer host
for all participants through completion and records synchronization. Host-local
claims and locks provide no cross-host coordination. Retry the original immutable
request when interrupted. Resolve durable intent before competing writes or
closure. Reconciliation keeps custody and records uncertainty; follow the
original transfer to completion if the sender release already landed.

For a supported manual move or transfer, preserve and hash the destination.
Write receiving kept objects first using
`tasks note <receiver> --stdin < receiving.txt`. Supply one complete
`retained: {…}` note per line. Invalid or empty input writes nothing. A valid
batch is validated and saved once in order. Verify all receiving records,
including committed bytes when required, before writing the sender's verified
released objects the same way. These are two separate writes. Receiver-only
progress preserves both copies.

## Attachment layout refusal

Until the project's executing ops-check admits a verified ledger-backed attachment
carrying host values, handle a layout refusal without bypassing any check:

1. Preserve exact raw bytes in the task's persistent directory; verify the copy
   before removing another. Record it as evidence with path, hash, purpose, owner
   and trigger.
2. Make a separate derivative with byte-preserving substitution. Use a
   one-to-one placeholder-to-original mapping. Reject ambiguous substitutions
   and tokens that collide with raw bytes or with each other. Write the exact
   mapping in a task note identifying the raw item and derivative. Keep the
   mapping out of the attachment.
3. Restore to a separate scratch file using the recorded mapping. Compare the
   restored bytes and SHA-256 with the preserved raw item before calling the
   derivative reconstructable. A failed round trip blocks that claim. Preserve
   the raw copy and its custody record through the round trip.
4. Attach normally with a caption labelling it a derivative and pointing to the
   raw record. Verify `tasks show` lists it and run the existing checks. Preserve
   the existing layout, privacy, publication and release boundaries. Handle other
   refusals using their own diagnostics.

This fallback ends for a project only when an implemented exemption ships and its
executing checker accepts the original ledger-backed attachment through normal
checks. Keep using the fallback until that check succeeds. The owner may then attach
verified raw bytes and record any separately verified disposition of the old copy.
Layout acceptance grants no publication permission or privacy exemption.

## Retention 1 contract (active writer version)

Use the [record schema](retention-v1-record.schema.json), the
[Manifest 1 schema](retention-v1-manifest.schema.json), and positive and negative
[cases](../../tests/fixtures/retention-contract/cases.json). The cases distinguish
structural verdicts from semantic expectations. Readers parse strict JSON and
reject duplicate keys, non-JSON constants, unknown fields and incompatible
versions or types. Historical unversioned records keep their original
interpretation under an explicitly supported historical reader.

Schemas check shapes. Consumers must check file versus directory requirements,
complete enumeration, digest basis, access, verified disposition, open task
owners and actual handoff agreement. Malformed history requires explicit
source-bound repair. See Tasks `docs/retention.md`. A verified release omits
current digest, manifest, action and handoff.

State queries derive from complete logical history at a pinned published basis,
including verified archive segments. Report the contract version,
repository/layout, commit and task path or supported snapshot, host filter,
completeness and diagnostics. Separate recorded intent and dated observations
from filesystem checks. Caches are disposable and revision-keyed. Incomplete
history may expose unaffected rows with diagnostics but cannot establish a
successful verification or disposal.

Tasks documents the shipped query and lifecycle behavior, including mode
requirements (Git bases, auto-commit for mutations), requests, cross-repository
operations, reconciliation and the exact phase receipts. Preserve original
requests and durable receipts. Lost local journals cannot erase committed
transitions. Use the manual procedures above only at their stated boundary.

## Execution workspaces (active placement)

This override of superpowers execution setup, task loop, resume, review packaging
and cleanup is active following the approved lore delivery. It applies to
supported-stage planned work and retained flow-trial units, the work that reads
`supported-workflow.md`. Experimental and pre-release planned work keeps the
execution skills' worktree-local `.superpowers/sdd/` workspace; the global Git
rule's inspection of that workspace before worktree removal still applies.
An execution keeps the workspace it started in: a worktree-local workspace is not
moved to this placement mid-plan, and a started external one is not folded back.
For new executions in scope, create one workspace at `$WORK_ROOT/<project>/<owning-task-id>/plans/<plan-key>/` on the
current host's declared persistent storage. Specs/plans stay in their profile's
authorized destination. Missing or inaccessible storage requires resolution, never
a guessed alternate root. Record host, literal path, owning task, plan repository
and path, and initial frozen revision in a task creation note immediately. A basename
collision needs a deliberately distinct key; resume reads the existing mapping.
Plan revisions do not silently change the key or workspace.

The open controller/standalone task owns the container. Children cite it without
copying its retained identity; independently owned outputs remain explicit exceptions.
Group only matching purpose, owner and cleanup trigger. Complete manifests include
all members and exceptions; directory membership grants no disposal authority.
A containing task directory is a namespace unless already independently recorded
as scratch, in which case its complete-manifest duties and nonrecursive metadata
placement still apply. Keep the owner open across review and activation gates.

Resolve lore's registered checkout once through `tasks projects`; use its explicit
`bin/plan-workspace-init`, `bin/plan-task-start` and `bin/plan-task-done` paths.
They are lore-owned scripts, not installed plugin modifications. Call from the
implementing code worktree:

```sh
"$LORE_ROOT/bin/plan-workspace-init" "$WORKSPACE" "$PLAN"
# Setup: baseline logs, pre-flight rows and other ledger lines go in after this.
"$LORE_ROOT/bin/plan-task-start" "$WORKSPACE" "$PLAN" "$N"
# Read the printed brief and preserve the printed BASE before changing code.
"$LORE_ROOT/bin/plan-task-done" "$WORKSPACE" "$PLAN" "$N" "$BASE" -- just test-one <focused arguments>
```

Here LORE_ROOT is the resolved checkout, WORKSPACE is the exact recorded per-plan
directory, PLAN is the frozen plan file, and N is its positive task number. Create
and record the empty workspace, then run `plan-workspace-init` as Setup's first
write there, before any baseline log, pre-flight row or other ledger line. It binds
the canonical `PLAN` path in `$WORKSPACE/plan-path` and writes the ledger header,
which is the execution skills' "create the ledger" step; rerunning it for the same
plan changes nothing. Start runs the same binding and identity checks, then
captures BASE once and extracts a digest-named brief via the pinned `task-brief`
script's explicit OUTFILE. `PLAN` remains bound to that canonical path recorded at
start: when resuming or calling `plan-task-done` from another checkout (such as
`main` after integrating a worktree branch that started with a relative in-tree
plan path), verify the plan bytes match and pass the recorded `$WORKSPACE/plan-path`
value rather than a relative path that resolves to the new checkout. Resume reuses
BASE and preserves old briefs when a reviewed plan revision changes. Read the new
brief; a hash-shaped name is not permission to skip frozen-input verification.
Init and start fail for an unmarked occupied directory (one holding files but no
`plan-path`) or another plan's ledger; start also fails for BASE outside HEAD
ancestry.

Completion runs the required command in the implementing worktree and preserves
its actual status and full output in a new attempt log. Failure appends an attempt,
never a completion. Success adds the task completion at BASE..HEAD; repeated
success at that HEAD keeps fresh attempt evidence without duplicating completion.
A correction at a new HEAD is checked again. The caller must first satisfy the
rest of the execution skill's completion contract: all expected results, meaningful
focused tests under the invoking checkout's policy, mandatory hygiene and committed
implementation. A zero exit from a policy skip is not test evidence; pass the
protected focused route, never a disabled broad target. Inspect the attempt log
and ledger on resume; a leftover log or lost tool reply alone proves nothing.
These local scripts assume one acting controller, not a distributed writer lock.

Do not invoke the pinned `sdd-workspace`, `task-start` or `task-done` for an external
workspace, and do not symlink its old worktree path. For subagent task briefs and
all task/corrective/final review packages, pass the external OUTFILE explicitly to
`task-brief` / `review-package`. This includes calls shown in execution references
and reviewer prompts. Give every review version a distinct report/package name,
then bind reviewed input, round, reviewer and member locator in the ledger. Keep
existing reviewer ownership and report-handoff rules; this changes no review gate.

Worktree removal follows the recorded external mapping, verifies the owner's
ledger is still reachable, and leaves that workspace retained. Workspace disposal
is separate: preserve required ledger rulings/deferred minors on the owner task,
resolve every manifest member and independent exception, and perform ordinary
verification and disposition checks. Neither a clean review nor a code-worktree
removal authorizes deletion of the external evidence.

Retire this interim route only after the installed and pinned upstream release
supports the generic root setting and its returned path matches the recorded
workspace. Upstream issues #1991/#2398 and closed PR #1999 are prior art; neither
the proposed variable name nor its `/sdd` suffix is promised here. A different
resolved path needs a separate migration decision, not a second ledger. No vendor,
plugin cache, shared launcher or host configuration is changed by these scripts.
