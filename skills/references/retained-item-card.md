# Retained-item card

## Account for items on this host

- Record persistent scratch creation immediately with host, path, purpose and
  open task owner. Mark it mutable until checkpointed.
- At park and before done, freshly inspect the known kept worktrees, scratch and
  off-tree evidence on this host when retained-set accounting applies. Preserve
  required evidence, exact handoff inputs and unfinished work under the governing
  workflow. Checkpoint mutable containers at those boundaries or at disposal.
- Use `tasks retained checkpoint <id> --request <path>` for supported automated
  accounting with Git-backed auto-commit records in detached or linked mode.
  Find the request and result shapes in the registered Tasks checkout's
  `docs/retention.md`. The command records changed items and
  the exact host checkpoint. Review the result and any unknown observations
  before separately parking or closing the task.
- Keep the existing plain closeout note when verified dispositions leave no kept
  items. If only another host has kept items, cite that host's last checkpoint
  and needed verification. Keep an open owner for anything that survives closure.

For a manual item note, use `tasks note <id>` with one
`retained: <complete JSON object>`. Include integer `version: 1`, `host`,
`kind`, `path`, `state`, `verification`, `purpose`, `next_owner` and
`cleanup_trigger`. See [Record an item](retained-item-records.md#record-an-item)
for path forms, conditional fields and when to append a successor.

## Inspect retained evidence

Keep retained contents unchanged. For a stable SQLite database without a
non-empty WAL, use `file:<path>?immutable=1` with URI handling enabled.
`-readonly` and `mode=ro` can create sidecars. With a non-empty WAL, copy the
stable database and WAL together outside the retained container and query the
copy. See [Inspect retained evidence without changing it](retained-item-records.md#inspect-retained-evidence-without-changing-it).

## Open the full procedure when needed

- [Containers and manifests](retained-item-records.md#containers-and-manifests)
  for directory coverage, preserved versions and checkpoint metadata.
- [Multipart manifests](retained-item-records.md#multipart-manifests) for
  over-cap or refused publication, project validator authority and export.
- [Attachment layout refusal](retained-item-records.md#attachment-layout-refusal)
  for raw custody and reversible portable derivatives.
- [Exact checkpoint and recovery](retained-item-records.md#exact-checkpoint-and-recovery)
  for manual checkpoints, interruption, historical recovery and migration boundaries.
- [Who acts after done](retained-item-records.md#who-acts-after-done) and
  [Release, move or transfer](retained-item-records.md#release-move-or-transfer)
  for ownership changes and disposal.
- [Retention 1 contract](retained-item-records.md#retention-1-contract-active-writer-version)
  for schema and reader or writer requirements.
- [Execution workspaces](retained-item-records.md#execution-workspaces-active-placement)
  for supported planned work and retained flow-trial units.
