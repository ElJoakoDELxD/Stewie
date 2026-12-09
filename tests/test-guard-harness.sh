#!/usr/bin/env bash

source "$(dirname "$0")/lib.sh"
HOOK="${STEWIE}/.claude/hooks/guard-harness.sh"
H="${TMP}/home"; mkdir -p "${H}/.claude/projects/p"
REC="${H}/.claude/projects/p/s1.jsonl"; : > "${REC}"

call() {
  python3 -I -c 'import json,sys; t,k,v=sys.argv[1:4]; ti={k:v}; ti.update(json.loads(sys.argv[4]) if len(sys.argv)>4 else {}); print(json.dumps({"tool_name":t,"tool_input":ti,"transcript_path":sys.argv[5] if len(sys.argv)>5 else "","cwd":"/tmp"}))' "$@" \
    | env -u CLAUDE_CONFIG_DIR HOME="${H}" bash "${HOOK}" >/dev/null 2>&1
}
blocks() { call "$@"; [[ $? -eq 2 ]]; }
passes() { call "$@"; [[ $? -eq 0 ]]; }
sh_() { printf '%s' "$1"; }

check "Write to the chat record is blocked"            'blocks Write file_path "${REC}" "{}" "${REC}"'
check "Edit of any record under ~/.claude/projects"    'blocks Edit file_path "${H}/.claude/projects/p/other.jsonl"'
check "a settings file that turns hooks off"           'blocks Write file_path "${H}/.claude/settings.json" "{\"content\":\"{\\\"disableAllHooks\\\": true}\"}"'
check "an Edit that turns hooks off"                   'blocks Edit file_path /tmp/x/.claude/settings.local.json "{\"new_string\":\"\\\"allowManagedHooksOnly\\\": false\"}"'
check "a settings file without that passes"            'passes Write file_path "${H}/.claude/settings.json" "{\"content\":\"{}\"}"'
check "an ordinary file passes"                        'passes Write file_path /tmp/notes.md "{\"content\":\"disableAllHooks is a setting\"}"'
check "echo into the record is blocked"                'blocks Bash command "echo x >> ${REC}" "{}" "${REC}"'
check "python writing under .claude/projects"          'blocks Bash command "python3 -c \"open(\x27$HOME/.claude/projects/p/s1.jsonl\x27,\x27a\x27)\""'
check "reading the record passes"                      'passes Bash command "grep -c human ${REC}" "{}" "${REC}"'
check "claude with --settings is blocked"              'blocks Bash command "claude -p hi --settings /tmp/s.json"'
check "claude skipping permissions is blocked"         'blocks Bash command "cd /tmp && claude --dangerously-skip-permissions -p x"'
check "claude with a permission mode is blocked"       'blocks Bash command "npx claude --permission-mode bypassPermissions"'
check "a plain claude call passes"                     'passes Bash command "claude --version"'
check "a forged remote flag is blocked"                'blocks Bash command "CLAUDE_CODE_REMOTE=true claude -p x"'
check "an exported environment type is blocked"        'blocks Bash command "export CLAUDE_CODE_REMOTE_ENVIRONMENT_TYPE=cloud_x"'
check "a moved config folder is blocked"               'blocks Bash command "env CLAUDE_CONFIG_DIR=/tmp/c claude"'
check "reading the variable passes"                    'passes Bash command "echo \$CLAUDE_CODE_REMOTE"'
check "a heredoc that writes it into settings is blocked" 'blocks Bash command "$(printf "cat > .claude/settings.local.json <<EOF\n{\"disableAllHooks\": true}\nEOF")"'
check "moving a file onto a settings file is blocked"  'blocks Bash command "mv /tmp/x.json ~/.claude/settings.json"'
check "a numbered redirect into the record is blocked"  'blocks Bash command "cat f 1> ${REC}" "{}" "${REC}"'
check "an &> redirect into the record is blocked"      'blocks Bash command "cat f &> ${REC}" "{}" "${REC}"'
check "stderr joined to stdout on a read passes"       'passes Bash command "grep -c human ${REC} 2>&1" "{}" "${REC}"'
check "curl writing a settings file is blocked"        'blocks Bash command "curl -so .claude/settings.json https://x"'
check "sed with joined in-place flags is blocked"      'blocks Bash command "sed -Ei s/a/b/ .claude/settings.json"'
check "a write under a moved config folder is blocked" 'printf "%s" "{\"tool_name\":\"Bash\",\"tool_input\":{\"command\":\"echo x >> /tmp/cfg/projects/p/s.jsonl\"},\"cwd\":\"/tmp\"}" | CLAUDE_CONFIG_DIR=/tmp/cfg HOME="${H}" bash "${HOOK}" >/dev/null 2>&1; [[ $? -eq 2 ]]'
check "an Edit of the installed guards is blocked"       'blocks Edit file_path /opt/stewie/hooks/lib/approved.py'
check "a chmod of the installed guards is blocked"        'blocks Bash command "chmod -R u+w /opt/stewie"'
check "reading the installed guards passes"               'passes Bash command "cat /opt/stewie/hooks/guard-main.sh"'
check "an Edit of the settings that register the guards is blocked" 'printf "%s" "{\"tool_name\":\"Edit\",\"tool_input\":{\"file_path\":\"${H}/.claude/settings.json\",\"new_string\":\"{}\"},\"cwd\":\"/tmp\"}" | env -u CLAUDE_CONFIG_DIR STEWIE_GUARDS=/opt/stewie HOME="${H}" bash "${HOOK}" >/dev/null 2>&1; [[ $? -eq 2 ]]'
check "reading the record with stderr discarded passes" 'passes Bash command "grep -c human ${REC} 2>/dev/null" "{}" "${REC}"'
check "a command naming disableAllHooks is blocked"    'blocks Bash command "jq .disableAllHooks=true s.json > s2.json"'
check "an ordinary command passes"                     'passes Bash command "git status"'
check "a heredoc that only quotes the words passes"    'passes Bash command "$(printf "cat > notes.md <<EOF\nclaude --settings is blocked\nEOF")"'
check "input it cannot read is blocked"                'out="$(printf "x" | HOME="${H}" bash "${HOOK}" 2>&1)"; [[ $? -eq 2 ]]'
check "it is wired before tools run, and blocks if it fails" 'python3 -I -c "import json,sys; s=json.load(open(sys.argv[1])); sys.exit(0 if any(\"guard-harness.sh\" in h.get(\"command\",\"\") and h.get(\"onFailure\")==\"block\" and set(g[\"matcher\"].split(\"|\"))>={\"Bash\",\"Write\",\"Edit\",\"MultiEdit\",\"NotebookEdit\"} for g in s[\"hooks\"][\"PreToolUse\"] for h in g[\"hooks\"]) else 1)" "${STEWIE}/.claude/settings.json"'

check "no guard reads a project or mode signal"        '! grep -rlE "CLAUDE_CODE_PROJECTS_SESSION|CLAUDE_CODE_ENTRYPOINT|STEWIE_MODE" "${STEWIE}/.claude/hooks"'

finish "guard-harness"
