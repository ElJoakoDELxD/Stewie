#!/usr/bin/env bash

source "$(dirname "$0")/lib.sh"
HOOK="${STEWIE}/.claude/hooks/learning.sh"
R="${TMP}/r"
T="${TMP}/ana.jsonl"

stop() { printf '{"hook_event_name":"Stop","session_id":"s1","transcript_path":"%s"%s}' "${T}" "${1:-}" | CLAUDE_PROJECT_DIR="${R}" bash "${HOOK}" 2>&1; }
quiet() { local out; out="$(stop "$@")" && [[ -z "${out}" ]]; }
asks() { stop "$@" | python3 -I -c 'import json, sys; d = json.load(sys.stdin); sys.exit(0 if d["decision"] == "block" and "learning.md" in d["reason"] and "Learning review" in d["reason"] else 1)'; }
person() { printf '{"type":"user","origin":{"kind":"human"},"message":{"content":"%s"}}\n' "$1" >> "${T}"; }
relay() { printf '{"type":"user","isMeta":true,"origin":{"kind":"peer"},"message":{"content":"%s"}}\n' "$1" >> "${T}"; }
review() { printf '{"type":"assistant","message":{"content":[{"type":"tool_use","id":"t%s","name":"Agent","input":{"description":"%s","prompt":"x"}}]}}\n' "${RANDOM}" "$1" >> "${T}"; }
optin() { sed -i "s/^learning-review: .*/learning-review: $1/" "${R}/.agent/agent.md"; }

fixture "${R}" ana
result "${MARK} agent=ana chat=s1" > "${T}"
person "hola"
check "no agent attached: silent"                       'quiet'
git -C "${R}" fetch -q origin agent/ana:agent/ana
git -C "${R}" worktree add -q "${R}/.agent" agent/ana
check "the form leaves it off: silent"                  'grep -q "^learning-review: off$" "${R}/.agent/agent.md" && quiet'
optin on
check "on, a message of the person unreviewed: asks"   'asks'
check "but never twice in a row"                        'quiet ",\"stop_hook_active\":true"'
review "Size critic, batch 2"
check "another subagent is not the review"              'asks'
review "Learning review of the last exchange"
check "a review launched after it: silent"             'quiet'
relay "a subagent reports"
check "a relay is not a message of the person"          'quiet'
person "y ahora?"
check "the next message of the person asks again"       'asks'
optin off
check "off again: silent"                               'quiet'
optin on
printf '%s\n' "$(result "${MARK} agent=bo chat=s1")" > "${T}"; person "hola"
check "a chat not declared as the agent: silent"        'quiet'
check "and the criterion is in one file"                '[[ -s "${STEWIE}/.claude/hooks/learning.md" ]] && grep -q "origin\":{\"kind\":\"human\"}" "${STEWIE}/.claude/hooks/learning.md"'
check "wired on Stop, as a command, not a model"        'python3 -I -c "import json, sys; s = json.load(open(sys.argv[1])); sys.exit(0 if any(h.get(\"type\") == \"command\" and h[\"command\"].endswith(\"/learning.sh\") for g in s[\"hooks\"][\"Stop\"] for h in g[\"hooks\"]) else 1)" "${STEWIE}/.claude/settings.json"'
finish learning
