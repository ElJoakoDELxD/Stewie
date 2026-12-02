#!/usr/bin/env bash

input="$(cat)"
root="${CLAUDE_PROJECT_DIR:-$PWD}"
[[ -f "${root}/.claude/hooks/guard-main.sh" ]] && exit 0

why="This session started on a branch that holds an agent's memory, not Stewie. Stewie's guards and tools live on the repository's main branch, so here every tool but reading is refused."
what="Tell the person, in plain words: open a new session on the repository's main branch; the agent is attached there. Change nothing here."

event="$(printf '%s' "${input}" | grep -o '"hook_event_name"[[:space:]]*:[[:space:]]*"[A-Za-z]*"' | head -1 | sed 's/.*"\([A-Za-z]*\)"$/\1/')"
tool="$(printf '%s' "${input}" | grep -o '"tool_name"[[:space:]]*:[[:space:]]*"[^"]*"' | head -1 | sed 's/.*"\([^"]*\)"$/\1/')"

case "${event}" in
  SessionStart|UserPromptSubmit) echo "${why} ${what}"; exit 0 ;;
esac
case "${tool}" in
  Read|Grep|Glob) exit 0 ;;
esac
echo "BLOCKED by .claude/stop.sh: ${why} ${what}" >&2
exit 2
