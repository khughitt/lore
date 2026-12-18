---
trigger: model_decision
description: Read before removing a worktree, or running git from a test, fixture or scratch script.
---
## Git

- A test, fixture or scratch script that runs git keeps it off the host's real config
  and repositories. Overriding `HOME` alone is not enough: with `XDG_CONFIG_HOME`
  still exported and no `~/.gitconfig` in the new `HOME`, `git config --global` writes
  to an existing `$XDG_CONFIG_HOME/git/config`, the user's real one. Set
  `GIT_CONFIG_GLOBAL` to a temporary file (or `/dev/null`, with `GIT_AUTHOR_*` and
  `GIT_COMMITTER_*` set) plus `GIT_CONFIG_NOSYSTEM=1`, or override `XDG_CONFIG_HOME`
  along with `HOME`, and prefer `git -c key=value` to `git config --global`. A git
  hook can export `GIT_DIR`, `GIT_INDEX_FILE` and `GIT_WORK_TREE`, which win over
  `git -C <dir>`: unset every inherited `GIT_*` variable before building a fixture,
  and before its first write assert that `git rev-parse --show-toplevel` is the fixture
  directory and that `git rev-parse --absolute-git-dir` and
  `git rev-parse --path-format=absolute --git-path index` both lie inside it (with only
  `GIT_DIR` set, the top level reads as the current directory while writes still reach
  the real repository; with only `GIT_INDEX_FILE` set, the first two read as the fixture
  while staging writes the other index). The exception is a script whose purpose is to
  write a real repository (a merge, commit, fetch or maintenance in a checkout or a
  records repository): for those commands keep the host's global and system git config,
  overriding none of `HOME`, `XDG_CONFIG_HOME`, `GIT_CONFIG_GLOBAL` and
  `GIT_CONFIG_NOSYSTEM`, and pass any extra setting as `git -c key=value`. Host safety
  settings, such as a synced tree's ref-packing policy, live only in that config. Such a
  script still unsets an inherited `GIT_DIR`, `GIT_INDEX_FILE` and `GIT_WORK_TREE` when
  it writes a repository other than the one whose hook launched it.
- Plain `git worktree remove` deletes ignored files without `--force`. Before any
  removal, list them (`git -C <path> status --ignored --porcelain`) and give each entry
  a disposition rather than archiving the lot. Discard what is regenerable (caches,
  build output, installed dependencies, config `just setup` hydrates) or already kept
  elsewhere (committed on a branch, attached to a task). Attach each small file still
  needed (a review screenshot, a report, a log) to the task it serves, one
  `tasks attach <id> <file> --caption "<what it shows>"` per file. Move the rare needed
  item too large to commit with a task record to that task's
  `$WORK_ROOT/<project>/<task-id>/` and record it using
  `~/.agents/skills/references/retained-item-card.md`. For a layout refusal, follow
  “Attachment layout refusal” in that directory's `retained-item-records.md`.
  Complete retained-set accounting follows “Retained items and plan workspaces” in
  `~/.agents/skills/references/supported-workflow.md` for supported work and
  flow-trial units that keep those rules. Early-stage work follows Decisions'
  preservation duty.
  Inspect worktree-local plan workspaces (`ls <path>/.superpowers/sdd/`)
  and follow every recorded external workspace mapping. Removing the code worktree
  leaves external workspaces with their recorded open owner; verify their ledgers
  remain discoverable from that task. Each plan workspace goes only after its ledger's `Ruling:` and
  `minor (deferred)` lines have reached the task record (a note or an attached
  ledger), other plans' included;
  otherwise attach its ledger, or move and note it as above, on the task its plan
  served, so the ledger is found from that task's record alone. Remove the tree only
  after `tasks show` lists each attachment and each moved copy's sha256 matches.
- `git worktree remove` refuses a worktree that holds a submodule, even a clean one.
  Force it (`git worktree unlock <path>`, then `git worktree remove --force <path>`)
  only when every check holds, and stop to resolve the first that fails: it is the
  task's own worktree; its branch is merged or kept; `git -C <path> status --porcelain`
  and `git -C <path> submodule foreach --recursive git status --porcelain` print
  nothing; `git -C <path> submodule status --recursive` shows no `+`, `-` or `U` prefix;
  the ignored-file check above holds; `tt-report` has run; no host pointer resolves
  into it. Never force by default.
