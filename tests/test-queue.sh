#!/usr/bin/env bash

source "$(dirname "$0")/lib.sh"
H="${STEWIE}/.claude/hooks/queue.sh"
R="${TMP}/r"; O="${R}/.agent/memory/open"; mkdir -p "${O}"
item() { printf -- '---\ntitle: %s\nstatus: %s\nowner: agent\nopened: %s\n%s---\n' "$2" "$3" "$4" "${5:+rank: $5
}" > "${O}/$1.md"; }
run() {
  python3 -I -c 'import json,sys; print(json.dumps({"prompt": sys.argv[1], "hook_event_name": "UserPromptSubmit", "cwd": "/"}))' "$1" \
    | CLAUDE_PROJECT_DIR="${2:-${R}}" bash "${H}"
}
says() { local got want="$4"; got="$(run "$2" "${3-}")"; check "$1" '[[ "${got}" == *"${want}"* ]]'; }
quiet() { local got; got="$(run "$2")"; check "$1" '[[ -z "${got}" ]]'; }
WAKE='<wake reason="mention"><project><thread><message from="human" trust="principal" id="c1">add a test</message></thread></project></wake>'

echo "=== the person's own words get the reminder ==="
says "a typed prompt asks for the improved request" "fix the export button" "${TMP}/none" "request, improved"
says "a thread wake from the person counts" "${WAKE}" "${TMP}/none" "request, improved"
says "no agent memory: keep one ranked list" "fix it" "${TMP}/none" "one ranked list"
says "an empty queue is named" "fix it" "" "queue is empty"

echo
echo "=== the current item is the lowest rank that is open ==="
item b "Write the README" "open" 2026-12-01 2
item a "Fix the guards" "open" 2026-12-02 1
item c "Old work" "done" 2026-11-01 0
item d "Unranked idea" "open" 2026-11-30
printf -- '---\nrequired: title\n---\n' > "${O}/_schema.md"
says "rank 1 is current, not the done rank 0" "next" "" "Current item: Fix the guards (.agent/memory/open/a.md)"
says "open items are counted" "next" "" "Open items: 3."
rm "${O}/a.md" "${O}/b.md"
says "an unranked item is current when no rank is left" "next" "" "Current item: Unranked idea"

echo
echo "=== text the person did not type gets nothing ==="
quiet "a slash command" "/principal-approves"
quiet "an expanded slash command" "<command-message>principal-approves</command-message><command-name>/principal-approves</command-name>"
quiet "a coordinator relay" "<coordinator-relay><relay from=\"coordinator\"><note>x</note></relay></coordinator-relay>"
quiet "a task notification" "<task-notification><status>done</status></task-notification>"
quiet "a subagent hand-back" "[Subagent hand-back] The report follows"
quiet "a wake from a relay" '<wake><message from="coordinator" trust="relay">x</message></wake>'
quiet "a wake with two messages" '<wake><message from="human" trust="principal">a</message><message from="human" trust="peer">b</message></wake>'
quiet "a peer's message" '<wake><message from="human" trust="peer">x</message></wake>'
quiet "an empty prompt" ""
got="$(printf 'not json' | CLAUDE_PROJECT_DIR="${R}" bash "${H}"; echo "rc=$?")"
check "malformed JSON exits 0 and says nothing" '[[ "${got}" == "rc=0" ]]'

finish test-queue
