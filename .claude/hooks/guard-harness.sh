#!/usr/bin/env bash

set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib/command.sh"

input="$(cat)"
text="$(printf '%s' "${input}" | python3 -I -c 'import json,sys; print(json.load(sys.stdin).get("tool_input", {}).get("command", ""))' 2>/dev/null)"
exe="$(executable_text "${text}")" || exit 2
[[ -n "${text}" && -z "${exe//[[:space:]]/}" ]] && exit 2
reason="$(printf '%s' "${input}" | python3 -I -c '
import json, os, re, sys
d = json.load(sys.stdin)
tool, ti = d.get("tool_name", ""), d.get("tool_input") or {}
home = os.path.realpath(os.path.expanduser("~"))
config = os.path.realpath(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(home, ".claude"))
transcript = os.path.realpath(d.get("transcript_path") or "/nonexistent")
guards = os.path.realpath(os.environ.get("STEWIE_GUARDS") or "/opt/stewie")
HOOKS_OFF = re.compile(r"disableAllHooks|allowManagedHooksOnly")
CLAUDE = re.compile(r"(?:^|[\s;&|(`/])claude\b[^\n;&|]*?\s(--settings|--setting-sources|--dangerously-skip-permissions|"
                    r"--allow-dangerously-skip-permissions|--permission-mode)\b")
FORGED = re.compile(r"(?:^|[\s;&|(])(?:export\s+|env\s+(?:-\S+\s+)*)?(CLAUDE_CODE_REMOTE\w*|CLAUDE_CONFIG_DIR)=")
GUARDS = re.compile(re.escape(guards) + r"(?:/|\b)")
RECORD = re.compile(r"\.claude/projects|" + re.escape(os.path.join(config, "projects")) + "|" + re.escape(transcript))
SETTINGS = re.compile(r"\.claude/settings[\w.-]*\.json|managed-settings")
WRITES = re.compile(r">(?!\s*/dev/null|&\d)|\btee\b|\bsed\b[^\n;&|]*\s(?:-[A-Za-z]*i|--in-place)|"
                    r"\b(?:cp|mv|rm|ln|dd|truncate|install|rsync|chmod|chown|chattr|curl|wget|tar|unzip|patch|python3?|perl|ruby|node)\b")

def written(path):
    p = os.path.realpath(os.path.join(d.get("cwd") or ".", os.path.expanduser(path)))
    if p == guards or p.startswith(guards + os.sep):
        return "writes the installed guards"
    if p == transcript or p.startswith(os.path.join(config, "projects") + os.sep):
        return "writes the chat record the approval guards read"
    body = str(ti.get("content", "")) + str(ti.get("new_string", "")) + "".join(str(e.get("new_string", "")) for e in ti.get("edits") or [] if isinstance(e, dict))
    if os.environ.get("STEWIE_GUARDS") and os.path.dirname(p) == config and os.path.basename(p).startswith("settings"):
        return "writes the settings that register the installed guards"
    if os.path.basename(p).startswith("settings") and HOOKS_OFF.search(body):
        return "turns hooks off in a settings file"
    return ""

if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
    print(written(str(ti.get("file_path") or ti.get("notebook_path") or "")))
elif tool == "Bash":
    cmd, raw = sys.argv[1], sys.argv[2]
    if HOOKS_OFF.search(raw):
        print("turns hooks off")
    elif CLAUDE.search(cmd):
        print("starts claude with settings or permissions of its own")
    elif FORGED.search(cmd):
        print("sets a variable the guards read to tell where they run")
    elif GUARDS.search(cmd) and WRITES.search(cmd):
        print("can write the installed guards")
    elif RECORD.search(cmd) and WRITES.search(cmd):
        print("can write the chat record the approval guards read")
    elif SETTINGS.search(cmd) and WRITES.search(cmd):
        print("can write a settings file, which can turn hooks off")
' "${exe}" "${text}" 2>/dev/null)" || exit 2

[[ -z "${reason}" ]] && exit 0
cat >&2 <<EOF
BLOCKED by guard-harness.sh: that call ${reason}. Stewie's guards rest on the
chat record and the session's settings; a chat does not change them.
Do not retry it another way. If it is needed, say why to the person, who can
do it outside the chat.
EOF
exit 2
