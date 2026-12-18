---
trigger: model_decision
description: Read before writing a command or runbook for the user to run, killing processes by pattern, looking up a project root, or reading a skill through the shell.
---
## Shell

- The user's interactive shell is Zsh, which the dotfiles configure. A command
  the user is to run in their own terminal (a runbook step, a recovery or resume
  command) is written for Zsh, whatever shell a harness's tool runs and whatever
  `SHELL` a process inherits. A command the user enters through a harness's own
  prompt, such as Claude Code's `!` prefix, runs in that harness's tool shell and is
  written for it. The user's word in a session overrides this.
- A runbook prefers one checked command per unavoidable manual phase: an executable
  script or tool that loads its own state and owns its failure handling. Never ask
  the user to turn on `errexit` (`set -e`) in their interactive shell, or to keep a
  sourced environment across a long runbook: one failure there closes the shell or
  strands a partial environment. A failed phase reports what it observed and one
  short command to resume or recover, and restores each persistent host change it
  made or names it as handed over.
- Claude Code's Bash tool runs bash (`CLAUDE_CODE_SHELL` in its settings); Codex's
  shell tool runs the login shell, zsh. Under zsh an unquoted word starting with `=`
  (`echo ===`) or a glob that matches nothing (`--include=*.py`) fails the whole
  command line: quote them (`echo '==='`, `--include='*.py'`).
- `tasks root <task-id>` takes a full task id and prints the registered root of its
  project (`--pretty` for the bare path); it refuses a bare prefix. To find a project
  by prefix, read `tasks projects --paths --pretty`, or the `root` field of its default
  JSON rows. Never invent an id to feed `root` or hardcode a host path. Both name the
  registered root, the main checkout: a command run without a scope inside a worktree
  still reads that worktree, and neither lookup replaces it.
- `pkill -f <pattern>` also matches the shell running it, whose command line contains
  the pattern, and kills it: use `pkill -f '[p]attern'` or kill the pid you recorded.
- A skill read through the shell rather than loaded natively is read completely before
  you rely on it, in explicit ranges (`sed -n '1,150p'`) small enough for both the
  command's output limit and the response that carries it: reads batched into one call
  share that response, so never concatenate large skills into one. Line counts do not
  bound bytes; size ranges from `wc -c`. Any truncation marker means the read is
  incomplete: fetch the omitted range in smaller calls before acting on the skill. A
  heading search or `head` locates content but does not replace reading it. A complete
  read already in context stands until truncation or context loss removes part of it.
- An empty or suspiciously small recursive search under a home directory assembled
  from symlinks (such as `~/.agents/skills`) is not evidence of absence. Rerun
  following links (`rg -L`, `fd -L`, `find -L`), or resolve the entry with
  `readlink -f <entry>` and search its owner checkout.
