---
name: specialist
description: Use when asked to use, load or act as a named specialist from a project recipe or a shared pack store.
---

# Load a specialist

1. Resolve lore with `tasks resolve lore --json`. Require one resolved result with an absolute root. Invoke that root's `bin/lore` by its quoted explicit path from the consuming project.
2. Run `specialist load NAME` for a local recipe. For a shared one, run `specialist load NAME --at REV`. An explicit HEAD resolves to the committed head printed in the header.
3. Read the whole output. Adopt the loaded role for this work and read the local layer. Each shared pack has a commit and tree ID. Local digests identify the working files read.
4. Pull a topic, skill, flow, transform or tool only when the work needs it. Copy the printed pull command, substituting the same explicit executable path for its leading lore. Keep the printed commit, resolution ID and store arguments. If the specialist now resolves differently, load it again and read the new header before continuing.
5. For a flow, use the printed `--flow PACK/FLOW` command and read on-entry fragments from the pinned paths it lists. For a skill, read its supporting files from the pinned directory printed by the pull. Cite statement IDs when relying on statements. A sourced statement still awaits independent verification. Say so when it determines a decision.
6. For a transform or tool, use the pinned executable and usage printed by its pull, substitute your inputs and parameters, and supply an existing empty output directory. A `declared` boundary is the author’s claim. Say so when it determines a decision. An `exercised` transform passed the recorded cases for the pinned bytes. Check that the session or user authorizes each applicable tool effect before running it, including any external reads, writes or network access.
7. On any other refusal, report the diagnostic and stop. Read shared content only through the pinned delivery commands.

