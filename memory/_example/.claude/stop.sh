#!/usr/bin/env bash

input="$(cat)"
root="${CLAUDE_PROJECT_DIR:-$PWD}"
[[ -f "${root}/.claude/hooks/guard-main.sh" ]] && exit 0

why="This session started on a branch that holds an agent's memory, not Stewie. Stewie's guards and tools live on the repository's main branch, so here every tool but reading is refused."
what="Tell the person, in plain words: open a new session on the repository's main branch; the agent is attached there. Change nothing here."

fields="$(printf '%s' "${input}" | python3 -I -c '
import json, sys
d = json.load(sys.stdin)
print(d.get("hook_event_name") or "", d.get("tool_name") or "")
' 2>/dev/null)"
read -r event tool <<< "${fields}"

case "${event}" in
  SessionStart|UserPromptSubmit) echo "${why} ${what}"; exit 0 ;;
esac
case "${tool}" in
  Read|Grep|Glob) exit 0 ;;
esac
echo "BLOCKED by .claude/stop.sh: ${why} ${what}" >&2
exit 2
