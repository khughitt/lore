## Shell

<!-- rule:75e7f21c701a459da0a4214251c22e1e begin -->
- The user's interactive shell is Zsh, which the dotfiles configure. A command
  the user is to run in their own terminal (a runbook step, a recovery or resume
  command) is written for Zsh, whatever shell a harness's tool runs and whatever
  `SHELL` a process inherits. A command the user enters through a harness's own
  prompt, such as Claude Code's `!` prefix, runs in that harness's tool shell and is
  written for it. The user's word in a session overrides this.
<!-- rule:75e7f21c701a459da0a4214251c22e1e end -->
<!-- rule:5f77e228119b4b69adbf91e447ebebaf begin -->
- A runbook prefers one checked command per unavoidable manual phase: an executable
  script or tool that loads its own state and owns its failure handling. Never ask
  the user to turn on `errexit` (`set -e`) in their interactive shell, or to keep a
  sourced environment across a long runbook: one failure there closes the shell or
  strands a partial environment. A failed phase reports what it observed and one
  short command to resume or recover, and restores each persistent host change it
  made or names it as handed over.
<!-- rule:5f77e228119b4b69adbf91e447ebebaf end -->
<!-- rule:5b1c2e9a734c498fb8285b1eb1cba9cf begin -->
- Claude Code's Bash tool runs bash (`CLAUDE_CODE_SHELL` in its settings); Codex's
  shell tool runs the login shell, zsh. Under zsh an unquoted word starting with `=`
  (`echo ===`) or a glob that matches nothing (`--include=*.py`) fails the whole
  command line: quote them (`echo '==='`, `--include='*.py'`).
<!-- rule:5b1c2e9a734c498fb8285b1eb1cba9cf end -->
<!-- rule:14ca161849ea4f398d3ce84106c6cfa2 begin -->
- `tasks root <task-id>` takes a full task id and prints the registered root of its
  project (`--pretty` for the bare path); it refuses a bare prefix. To find a project
  by prefix, read `tasks projects --paths --pretty`, or the `root` field of its default
  JSON rows. Never invent an id to feed `root` or hardcode a host path. Both name the
  registered root, the main checkout: a command run without a scope inside a worktree
  still reads that worktree, and neither lookup replaces it.
<!-- rule:14ca161849ea4f398d3ce84106c6cfa2 end -->
<!-- rule:b94c3ae8c7ca4e1db9a4c1502357ebe0 begin -->
- `pkill -f <pattern>` also matches the shell running it, whose command line contains
  the pattern, and kills it: use `pkill -f '[p]attern'` or kill the pid you recorded.
<!-- rule:b94c3ae8c7ca4e1db9a4c1502357ebe0 end -->
<!-- rule:0472de81465f41dcb870eec7f86bfa47 begin -->
- A skill read through the shell rather than loaded natively is read completely before
  you rely on it, in explicit ranges (`sed -n '1,150p'`) small enough for both the
  command's output limit and the response that carries it: reads batched into one call
  share that response, so never concatenate large skills into one. Line counts do not
  bound bytes; size ranges from `wc -c`. Any truncation marker means the read is
  incomplete: fetch the omitted range in smaller calls before acting on the skill. A
  heading search or `head` locates content but does not replace reading it. A complete
  read already in context stands until truncation or context loss removes part of it.
<!-- rule:0472de81465f41dcb870eec7f86bfa47 end -->
<!-- rule:57a265755a39447d85cf71bbb5ba1b44 begin -->
- An empty or suspiciously small recursive search under a home directory assembled
  from symlinks (such as `~/.agents/skills`) is not evidence of absence. Rerun
  following links (`rg -L`, `fd -L`, `find -L`), or resolve the entry with
  `readlink -f <entry>` and search its owner checkout.
<!-- rule:57a265755a39447d85cf71bbb5ba1b44 end -->
