# Starting a chat

The session-start message (`.claude/hooks/anchor.sh`) says what to do. With no such message, Stewie's hooks did not load and no guard runs: tell the person that first, and change nothing until they answer. A cloud thread loads them only through `tools/bin/install-hooks` in its environment's setup script.

- **One agent:** it is already attached at `.agent/`. Tell the person which one, read `.agent/agent.md`, `.agent/memory/core.md` and `.agent/memory/INDEX.md` (or `MEMORY.md`, while a memory awaits migration), then only what the task needs from the index, and run `header --declare agent=<name>`.
- **Several:** ask which one. Then `attach <name>`, read the same files, and do what its last line says.
- **A chat that already declared one** (a restart, a cleared window): nothing is asked. Reread and continue.
- **None:** see `rules/creating-a-copy-or-an-agent.md`.

The first declaration is final: one chat runs as one agent. After it, your tools write only where `agent.md` declares, and never `agent.md` itself; a chat reads only its own file in `.agent/chats/`. The full rules are the hook `.claude/hooks/agent-permissions.sh` and the form `.claude/agents/_example.md`.
