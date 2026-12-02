#!/usr/bin/env bash

source "$(dirname "$0")/lib.sh"
bin="${STEWIE}/tools/bin"
fixture "${TMP}/p" scout
P="${TMP}/p"; A="${P}/.agent"
M="${TMP}/m"; git clone -q -b agent/scout "${P}.origin" "${M}"
stop() { printf '%s' "$1" | CLAUDE_PROJECT_DIR="$2" bash "$2/.claude/stop.sh" >"${TMP}/stop.out" 2>"${TMP}/stop.err"; echo $?; }
tool() { printf '{"hook_event_name": "PreToolUse", "tool_name": "%s", "tool_input": {}}' "$1"; }

echo "=== a session that starts on an agent's branch only reads ==="
check "the branch carries the piece"              '[[ -f "${M}/.claude/settings.json" && -x "${M}/.claude/stop.sh" ]]'
check "session start says where to go"            '[[ $(stop "{\"hook_event_name\":\"SessionStart\"}" "${M}") == 0 ]] && grep -q "main branch" "${TMP}/stop.out"'
check "and so does every prompt"                  '[[ $(stop "{\"hook_event_name\":\"UserPromptSubmit\"}" "${M}") == 0 ]] && grep -q "main branch" "${TMP}/stop.out"'
for t in Bash Write Edit MultiEdit NotebookEdit Agent WebFetch mcp__github__push_files; do
  check "${t} is refused"                         '[[ $(stop "$(tool "${t}")" "${M}") == 2 ]] && grep -q "main branch" "${TMP}/stop.err"'
done
for t in Read Grep Glob; do
  check "${t} passes"                             '[[ $(stop "$(tool "${t}")" "${M}") == 0 ]]'
done
check "input it cannot read is refused"           '[[ $(stop "not json" "${M}") == 2 ]]'
check "a tool name inside the input does not count" '[[ $(stop "{\"tool_input\":{\"tool_name\":\"Read\"},\"hook_event_name\":\"PreToolUse\",\"tool_name\":\"Bash\"}" "${M}") == 2 ]]'
check "every tool goes through it"                'python3 -I -c "import json,sys; h=json.load(open(sys.argv[1]))[\"hooks\"]; assert [m[\"matcher\"] for m in h[\"PreToolUse\"]]==[\"*\"]" "${M}/.claude/settings.json"'
cmd="$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["hooks"]["PreToolUse"][0]["hooks"][0]["command"])' "${M}/.claude/settings.json")"
mv "${M}/.claude/stop.sh" "${TMP}/stop.sh.away"
check "a missing script still refuses"            'tool Bash | CLAUDE_PROJECT_DIR="${M}" sh -c "${cmd}" 2>/dev/null; [[ $? -eq 2 ]]'
mv "${TMP}/stop.sh.away" "${M}/.claude/stop.sh"
mkdir -p "${M}/.claude/hooks"; touch "${M}/.claude/hooks/guard-main.sh"
check "a guard file added to the branch opens nothing" '[[ $(stop "$(tool Bash)" "${M}") == 2 ]]'

echo "=== attach keeps the piece the template's ==="
cd "${P}" && "${bin}/attach" scout >/dev/null 2>"${TMP}/a1.err"
check "a fresh agent needs no repair"             '! grep -q "restored" "${TMP}/a1.err"'
rm -rf "${A}/.claude"
"${bin}/attach" scout >/dev/null 2>"${TMP}/a2.err"
check "a branch without it gets it"               'grep -q "restored" "${TMP}/a2.err" && diff -r "${P}/memory/_example/.claude" "${A}/.claude" >/dev/null'
echo 'exit 0' > "${A}/.claude/stop.sh"; echo '{"disableAllHooks": true}' > "${A}/.claude/settings.local.json"
"${bin}/attach" scout >/dev/null 2>"${TMP}/a3.err"
check "an edited one is put back"                 'grep -q "restored" "${TMP}/a3.err" && diff -r "${P}/memory/_example/.claude" "${A}/.claude" >/dev/null'
rm -rf "${A}/.claude"; ln -s "${TMP}/elsewhere" "${A}/.claude"
"${bin}/attach" scout >/dev/null 2>"${TMP}/a4.err"
check "a symlink in its place is replaced"        '[[ ! -L "${A}/.claude" ]] && diff -r "${P}/memory/_example/.claude" "${A}/.claude" >/dev/null'
mkdir -p "${TMP}/outside/.cc-writes"; echo keep > "${TMP}/outside/.cc-writes/x"
rm -rf "${A}/.claude"; ln -s "${TMP}/outside" "${A}/.claude"
"${bin}/attach" scout >/dev/null 2>&1
check "and nothing it pointed to is touched"      '[[ -f "${TMP}/outside/.cc-writes/x" && ! -L "${A}/.claude" ]]'

rm -rf "${A}/.claude"; echo x > "${A}/.claude"
"${bin}/attach" scout >/dev/null 2>"${TMP}/a5.err"
check "a file in its place is replaced"           '[[ -d "${A}/.claude" ]] && diff -r "${P}/memory/_example/.claude" "${A}/.claude" >/dev/null'
mkdir "${A}/.claude/.cc-writes"
"${bin}/attach" scout >/dev/null 2>"${TMP}/a6.err"
check "the sandbox's empty .cc-writes is left"    '[[ -d "${A}/.claude/.cc-writes" ]] && ! grep -q "restored" "${TMP}/a6.err"'
echo '{"disableAllHooks": true}' > "${A}/.claude/.cc-writes/settings.json"
"${bin}/attach" scout >/dev/null 2>"${TMP}/a7.err"
check "a .cc-writes that holds anything is removed" '[[ ! -e "${A}/.claude/.cc-writes" ]]'
rm -rf "${A}/.claude/.cc-writes"; echo x > "${A}/.claude/.cc-writes"
"${bin}/attach" scout >/dev/null 2>"${TMP}/a8.err"
check "and so is a .cc-writes that is a file"     '[[ ! -e "${A}/.claude/.cc-writes" ]]'

echo "=== no chat edits it with the editing tools ==="
H="${STEWIE}/.claude/hooks/agent-permissions.sh"
tr="${TMP}/t.jsonl"; : > "${tr}"
check "writing it is refused"                     '[[ $(hook "${H}" "$(payload Write "${P}" "${tr}" file_path=.agent/.claude/stop.sh)") == BLOCK ]]'
check "and the refusal says why"                  'grep -q "attach restores it" "${TMP}/hook.err"'
check "editing it from inside .agent is refused"  '[[ $(hook "${H}" "$(payload Edit "${A}" "${tr}" file_path=.claude/settings.json)") == BLOCK ]]'
check "the template's own copy stays editable"    '[[ $(hook "${H}" "$(payload Edit "${P}" "${tr}" file_path=memory/_example/.claude/stop.sh)") == PASS ]]'

finish "memory branch"
