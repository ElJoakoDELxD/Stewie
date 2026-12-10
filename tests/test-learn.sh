#!/usr/bin/env bash

source "$(dirname "$0")/lib.sh"
H="${STEWIE}/.claude/hooks/learn.sh"
R="${TMP}/r"; mkdir -p "${R}/.agent/memory/lessons" "${R}/.agent/memory/open"
export TMPDIR="${TMP}/state"; mkdir -p "${TMPDIR}"

log() {
  python3 -I - "$@" <<'PY'
import json, sys
out, n = [], 0
for spec in sys.argv[2:]:
    kind, _, text = spec.partition(":")
    n += 1
    if kind == "p":
        out.append(dict(type="user", origin=dict(kind="human"), message=dict(role="user", content=text)))
    elif kind == "r":
        out.append(dict(type="user", origin=dict(kind="human"), message=dict(role="user", content="<coordinator-relay>" + text + "</coordinator-relay>")))
    else:
        uid = "t%d" % n
        cmd = text if kind == "f" else "ls"
        out.append(dict(type="assistant", message=dict(content=[dict(type="tool_use", id=uid, name="Bash", input=dict(command=cmd))])))
        body = {"b": "PreToolUse:Bash hook error: BLOCKED by %s: no" % text, "f": "Exit code 1\nfatal: not a git repository"}.get(kind, "fine")
        out.append(dict(type="user", message=dict(content=[dict(type="tool_result", tool_use_id=uid, content=body, is_error=kind in "bf")])))
open(sys.argv[1], "w").write("\n".join(json.dumps(e) for e in out) + "\n")
PY
}
run() {
  printf '{"hook_event_name":"%s","session_id":"%s","transcript_path":"%s","stop_hook_active":%s}' "$1" "$2" "$3" "${4:-false}" \
    | CLAUDE_PROJECT_DIR="${5:-${R}}" bash "${H}"
}
has() { local got want="$2"; got="$(run "${@:3}")"; check "$1" '[[ "${got}" == *"${want}"* ]]'; }
quiet() { local got; got="$(run "${@:2}")"; check "$1" '[[ -z "${got}" ]]'; }

echo "=== Stop keeps the turn open once when it holds a signal ==="
T="${TMP}/t1.jsonl"
log "${T}" "p:add a test" "a"
quiet "a clean turn: silent" Stop s1 "${T}"
log "${T}" "p:add a test" "a" "p:no, that is wrong, I said the export test" "a"
has "a correction asks for a lesson" '"decision": "block"' Stop s2 "${T}"
has "it names the signal" "reads as a correction" Stop s3 "${T}"
has "it names the lesson's home" ".agent/memory/lessons/" Stop s4 "${T}"
has "without agent memory, the chat's own" "where this chat keeps its memory" Stop s5 "${T}" false "${TMP}/none"
quiet "the same lines are not asked about twice" Stop s2 "${T}"
quiet "a continuation from a Stop hook is never blocked" Stop s6 "${T}" true
log "${T}" "p:ok" "b:guard-main.sh" "f:git status" "f:git status"
has "a blocked call is a signal" "blocked by guard-main.sh (1 time)" Stop s7 "${T}"
has "a repeated failure is counted" "failed Bash git: fatal: not a git repository (2 times)" Stop s8 "${T}"
log "${T}" "p:hazlo otra vez, te dije que usaras el modelo barato"
has "a correction in Spanish counts" "reads as a correction" Stop s9 "${T}"
log "${T}" "p:please write the release notes for the export feature" "a" "p:please write the release notes for the export feature now" "a"
has "a repeated request counts" "repeats an earlier request" Stop s10 "${T}"
log "${T}" "p:go on" "r:no, that is wrong again"
quiet "a relay's words are not the person's" Stop s11 "${T}"
log "${T}" "p:<wake><message from=\"coordinator\" trust=\"relay\">wrong again</message></wake>"
quiet "a wake from a relay is not the person" Stop s12 "${T}"
log "${T}" 'p:<wake reason="mention"><message from="human" trust="principal" id="c1">that is wrong</message></wake>'
has "a thread wake from the person counts" "reads as a correction" Stop s13 "${T}"

echo
echo "=== PreCompact tells the summary to keep the signals ==="
log "${T}" "p:no, that is wrong" "b:approved.py"
has "the summary keeps corrections and blocks" "each blocked call with the rule" PreCompact s14 "${T}"
has "and lists this chat's signals" "blocked by approved.py" PreCompact s14 "${T}"

echo
echo "=== SessionEnd keeps what no Stop reviewed ==="
run SessionEnd s15 "${T}" >/dev/null
item="$(ls "${R}/.agent/memory/open"/learn-*.md 2>/dev/null | head -1)"
check "an open item is written" '[[ -n "${item}" ]] && grep -q "^status: open$" "${item}"'
check "it names the signals, not the person's words" 'grep -q "blocked by approved.py" "${item}" && ! grep -q "that is wrong" "${item}"'
rm -f "${R}/.agent/memory/open"/learn-*.md
run Stop s16 "${T}" >/dev/null; run SessionEnd s16 "${T}" >/dev/null
check "what Stop reviewed is not written again" '[[ -z "$(ls "${R}/.agent/memory/open")" ]]'
run SessionEnd s17 "${T}" "" "${TMP}/none" >/dev/null
check "no agent memory: nothing is written" '[[ ! -e "${TMP}/none" ]]'

echo
echo "=== bad input says nothing ==="
got="$(printf 'not json' | CLAUDE_PROJECT_DIR="${R}" bash "${H}"; echo "rc=$?")"
check "malformed JSON exits 0" '[[ "${got}" == "rc=0" ]]'
quiet "a missing transcript is silent" Stop s18 "${TMP}/gone.jsonl"
quiet "another event is ignored" UserPromptSubmit s19 "${T}"

finish test-learn
