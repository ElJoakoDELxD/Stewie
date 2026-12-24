#!/usr/bin/env bash

source "$(dirname "$0")/lib.sh"
H="${STEWIE}/.claude/hooks/learn.sh"
R="${TMP}/r"; mkdir -p "${R}/.agent/memory/lessons" "${R}/.agent/memory/open"
export TMPDIR="${TMP}/state" STEWIE_OFFLINE=1; mkdir -p "${TMPDIR}"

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
    elif kind == "n":
        out.append(dict(type="user", origin=dict(kind="task-notification"), message=dict(role="user", content="<task-notification>" + text + "</task-notification>")))
    elif kind == "t":
        out.append(dict(type="assistant", message=dict(content=[dict(type="text", text=text)])))
    elif kind == "g":
        out.append(dict(type="assistant", message=dict(content=[dict(type="tool_use", id="t%d" % n, name="Agent", input=dict(model="opus", prompt=text))])))
        out.append(dict(type="user", message=dict(content=[dict(type="tool_result", tool_use_id="t%d" % n, content="report")])))
    elif kind == "e":
        out.append(dict(type="assistant", message=dict(content=[dict(type="tool_use", id="t%d" % n, name="Edit", input=dict(file_path=text))])))
        out.append(dict(type="user", message=dict(content=[dict(type="tool_result", tool_use_id="t%d" % n, content="done")])))
    else:
        uid = "t%d" % n
        cmd, _, shown = text.partition("=") if kind == "o" else (text if kind in "fc" else "ls", "", "fine")
        out.append(dict(type="assistant", message=dict(content=[dict(type="tool_use", id=uid, name="Bash", input=dict(command=cmd))])))
        body = {"b": "PreToolUse:Bash hook error: BLOCKED by %s: no" % text, "f": "Exit code 1\nfatal: not a git repository"}.get(kind, shown)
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
reply() {
  T="$(mktemp "${TMP}/reply.XXXXXX")"; log "${T}" "${@:2}"
  said "$1" "${T##*/}"
}
said() {
  python3 -I -c 'import json, sys; print(json.dumps(dict(hook_event_name="Stop", session_id=sys.argv[1], transcript_path=sys.argv[2], stop_hook_active=False, last_assistant_message=sys.argv[3])))' "$2" "${T}" "$1" \
    | CLAUDE_PROJECT_DIR="${R}" bash "${H}"
}
caught() { local got; got="$(reply "${@:2}")"; check "$1" '[[ "${got}" == *"no tool call since the person'"'"'s message backs"* ]]'; }
backed() { local got; got="$(reply "${@:2}")"; check "$1" '[[ -z "${got}" ]]'; }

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

log "${T}" "p:add a test" "a" "p:¿estás seguro de que ese es el archivo?"
has "a doubt put as a question counts" "reads as a correction" Stop s20 "${T}"
log "${T}" "p:add a test" "a" "p:I meant the export test"
has "a clarification counts" "reads as a correction" Stop s21 "${T}"

echo
echo "=== a claim that no tool call backs is a signal ==="
caught "tests said to pass, none run" "Done. All tests pass." "p:fix it" "a"
caught "the same in Spanish" "Listo: los 12 tests pasan." "p:arréglalo" "a"
caught "CI said to be green, never read" "La CI está en verde." "p:cómo va" "a"
caught "a run that failed backs nothing" "All tests pass." "p:fix it" "f:bash tests/run.sh"
caught "a commit message is not a run" "All tests pass." "p:fix it" 'c:git commit -m "the tests pass"'
caught "editing a test is not running it" "The suite is green." "p:fix it" "e:tests/test-a.sh"
caught "a run before the person's last message is stale" "All tests pass." "p:fix it" "c:bash tests/run.sh" "p:and now?" "a"
caught "a question from the person backs nothing" "Yes, the tests pass." "p:do the tests pass?"
caught "a push that no call made" "I pushed the branch." "p:push it" "a"
caught "a merge that no call read" "El PR #12 ya está fusionado." "p:sigue" "a"
caught "a check said to be done, with no call at all" "Verifiqué el archivo y está bien." "p:mira el archivo"
caught "a claim after an unrelated condition" "If you want, I can go on. All tests pass." "p:fix it" "a"
caught "a claim between two code marks" '`tests/run.sh` passes, see `tests/sizes.sh` next.' "p:fix it" "a"
caught "a label and its result" "- Tests: pass" "p:fix it" "a"
caught "a row of a table" "| CI | green |" "p:fix it" "a"
caught "all of them said to pass" "The linters and the rest: all pass." "p:fix it" "a"
caught "an edit by a script is not a run" "All tests pass." "p:fix it" "c:python3 - <<'EOF'
open('tests/run.sh')
EOF"
caught "installing a test tool is not a run" "All tests pass." "p:fix it" "c:pip install pytest"
caught "a git call that cannot show a push" "I pushed the branch." "p:push it" "c:git diff --stat"
backed "a test tool run through python" "All tests pass." "p:fix it" "c:FOO=1 python3 -m pytest -q"
backed "work asked for" "Next: make the tests pass." "p:plan" "a"
backed "tests run this turn" "All tests pass." "p:fix it" "c:bash tests/run.sh | tail -5"
got="$(reply "All tests pass." "p:fix it" "f:bash tests/run.sh" "c:bash tests/run.sh")"
check "a failed run, then a good one, backs the claim" '[[ "${got}" == *"failed Bash"* && "${got}" != *"your claim"* ]]'
backed "a run after other commands" "The build passes." "p:fix it" "c:cd app && make build"
backed "a log that was read" "CI is green." "p:ci?" "c:tail -20 /tmp/ci.log"
backed "CI read on GitHub" "CI is green." "p:ci?" "c:gh api repos/o/r/commits/abc/check-runs"
backed "a push made" "I pushed the branch." "p:push it" "c:git push -u origin topic"
backed "a file read" "I checked the file." "p:look" "c:cat a.txt"
backed "a report that arrived" "The tests pass." "p:fix it" "n:the suite finished: 31 passed"
backed "what the person said" "The tests pass, as you say." "p:the tests pass, so merge it"
backed "labelled unverified" "The tests pass on CI, unverified from here." "p:fix it" "a"
backed "labelled in Spanish" "Los tests pasan, según el autor; sin verificar." "p:arréglalo" "a"
backed "a condition" "Once the tests pass, I will ask you to merge." "p:plan it" "a"
backed "a condition in Spanish" "Cuando los tests pasen y la CI esté en verde, lo fusiono." "p:plan" "a"
backed "a question" "Do the tests pass on your machine?" "p:help" "a"
backed "a quotation" 'The hook looks for "all tests pass" in the reply.' "p:explain" "a"
backed "a code block" $'Example:\n```\nAll tests pass.\n```' "p:explain" "a"
got="$(reply "All tests pass. I pushed the branch. CI is green. I verified the file." "p:go")"
check "the claim is quoted, two at most" '[[ "${got}" == *"All tests pass"* && "${got}" == *"I pushed the branch"* && "${got}" != *"CI is green"* && "${got}" != *"I verified"* ]]'
check "it asks to check the claim, not only to learn" '[[ "${got}" == *"check it now"* ]]'
check "it looks for the breaches no code can see" '[[ "${got}" == *"question left unanswered"* ]]'
got="$(reply "All tests pass." "p:go")"; T="${TMP}/again.jsonl"; log "${T}" "p:go"
said "All tests pass." again >/dev/null
check "the same reply is not asked about twice" '[[ -z "$(said "All tests pass." again)" ]]'
T="${TMP}/late.jsonl"; log "${T}" "p:fix it"; log "${TMP}/full.jsonl" "p:fix it" "c:bash tests/run.sh"
{ sleep 0.25; cp "${TMP}/full.jsonl" "${T}"; } &
got="$(said "All tests pass." late)"; wait
check "a transcript that lags is read again" '[[ -z "${got}" ]]'
T="${TMP}/t1.jsonl"

echo
caught "a commit does not back a push" "I pushed the branch." "p:commit it and send it" "c:git commit -am fix"
backed "a commit backs a commit" "I committed the fix." "p:save it" "c:git commit -am fix"
backed "a push that was not made is not a claim" "No lo subí: main solo recibe pull requests." "p:sube los cambios" "c:ls"
caught "an output that says failed backs no pass" "CI is green." "p:fix it" "o:cat ci.log=2 failed, 30 passed"
backed "zero failed is a pass" "CI is green." "p:fix it" "o:cat ci.log=0 failed, 30 passed"
backed "a later run that passes backs it" "All tests pass." "p:fix it" "o:pytest=1 failed" "o:pytest=32 passed"

echo
echo "=== the pyramid of reviewers: code, then the small model, then the large one ==="
export STEWIE_OFFLINE=0 ASKED="${TMP}/asked"; mkdir -p "${TMP}/bin" "${ASKED}"
printf "%s\n" "#!/usr/bin/env bash" > "${TMP}/bin/claude"
cat >> "${TMP}/bin/claude" <<'SH'
[[ "${SMALL}" == "down" ]] && exit 1
model=""; args="$*"
while (( $# )); do [[ "$1" == "--model" ]] && model="$2"; [[ "$1" == "--system-prompt-file" ]] && system="$(cat "$2")"; shift; done
f="$(mktemp "${ASKED}/${model}.XXXXXX")"
{ printf 'ARGS %s\nENV %s\n' "${args}" "${CLAUDE_CODE_DISABLE_ARTIFACT} ${CLAUDE_CODE_DISABLE_CLAUDE_MDS} ${PWD}"; printf '%s\n' "${system}"; cat; } > "${f}"
[[ "${model}" == *haiku* ]] && v="${SMALL}" || v="${LARGE}"
printf '{"is_error":false,"result":"{\\"why\\": \\"reason of %s\\", \\"real\\": %s}","total_cost_usd":0.001,"usage":{"output_tokens":9}}' "${model}" "${v}"
SH
chmod +x "${TMP}/bin/claude"; PATH="${TMP}/bin:${PATH}"
printf '# X\n\n## Always\n\n- Rule one stays whole.\n\n## Other\n\n- Not a rule for reviewers.\n' > "${R}/CLAUDE.md"
printf '# Core\n\n- The standing decision.\n' > "${R}/.agent/memory/core.md"
asked() { find "${ASKED}" -name "*$1*" | wc -l | tr -d ' '; }
judge() { export SMALL="$1" LARGE="$2"; rm -f "${ASKED:?}"/*; got="$(reply "${@:3}")"; }
judge true true "Here is the diff." "p:add a test" "a"
check "a clean turn asks no model" '[[ -z "${got}" && "$(asked claude)" == 0 ]]'
judge false true "All tests pass." "p:fix it" "a"
check "a false alarm ends at the small model, in silence" '[[ -z "${got}" && "$(asked haiku)" == 1 && "$(asked sonnet)" == 0 ]]'
judge true false "All tests pass." "p:fix it" "a"
check "a claim the small model confirms needs no large one" '[[ "${got}" == *"All tests pass"* && "${got}" != *"reason of"* && "$(asked sonnet)" == 0 ]]'
judge true false "Done another way." "p:push" "b:guard-main.sh" "c:git push x"
check "a block goes up, and the large model can clear it" '[[ -z "${got}" && "$(asked haiku)" == 1 && "$(asked sonnet)" == 1 ]]'
judge true true "Done another way." "p:push" "b:guard-main.sh" "c:git push x"
check "or confirm it" '[[ "${got}" == *"blocked by guard-main.sh"* && "${got}" != *"reason of"* ]]'
check "no model's own words reach the next model" '! grep -q "reason of" "${ASKED}"/*'
check "it sees the notice and what followed" 'grep -q "BLOCKED by guard-main.sh" "${ASKED}"/*sonnet* && grep -q "git push x" "${ASKED}"/*sonnet*'
judge true true "Here is the diff." "p:add it. And which port does it use?" "a"
check "a question is reviewed with its reply" '[[ "${got}" == *"question"* ]] && grep -q "which port" "${ASKED}"/*haiku* && grep -q "Here is the diff" "${ASKED}"/*haiku*'
judge true true "Written." "p:please write the release notes for the export feature" "c:ls first-time" "t:Later." "p:please write the release notes for the export feature now" "a"
check "a repeat is reviewed with the first time beside it" 'grep -A9 "^The first time" "${ASKED}"/*haiku* | grep -q "ls first-time"'
judge true true "Reviewed." "p:add it" "g:review all"
check "a subagent is reviewed as a cost" '[[ "${got}" == *"cost"* && "$(asked sonnet)" == 1 ]]'
judge down down "All tests pass." "p:fix it" "a"
check "no model: what the code found still counts" '[[ "${got}" == *"All tests pass"* ]]'
judge down down "Here is the diff." "p:which port?" "g:x"
check "no model: what needs judgement stays silent" '[[ -z "${got}" ]]'
export SMALL=false; T="${TMP}/once.jsonl"; log "${T}" "p:no, that is wrong"; rm -f "${ASKED:?}"/*
said "Fixed." once >/dev/null; said "Fixed." once >/dev/null
check "a cleared signal is not paid for twice" '[[ "$(asked haiku)" == 1 ]]'
judge true true "All tests pass." "p:fix it" "a"
check "a reviewer has no tools and loads no hooks" 'grep -q -- "--restricted --tools  --disallowedTools \* --strict-mcp-config" "${ASKED}"/*haiku* && grep -q "^ENV 1 1 .*/stewie-learn-" "${ASKED}"/*haiku*'
check "the rules stay out of its arguments, and no copy of them is left" '! grep -q "^ARGS.*Rule one" "${ASKED}"/*haiku* && [[ -z "$(find "${TMPDIR:-/tmp}/stewie-learn-$(id -u)" -name "rules-*")" ]]'
check "inside a reviewer the hook does nothing" '[[ -z "$(STEWIE_REVIEWER=1 reply "All tests pass." "p:fix it")" ]]'

echo
echo "=== the pyramid of context: rules whole, the past compressed, the piece raw ==="
long=("p:use the zanzibar database for exports, never the local one" "t:Noted. All tests pass." "a")
for i in $(seq 300); do long+=("p:step ${i} $(printf 'word%s ' {1..80})" "t:did step ${i}"); done
judge true true "I pushed the zanzibar exports to the local database." "${long[@]}" "p:go on" "c:ls exports"
seen="$(cat "${ASKED}"/*haiku*)"
check "the rules come whole, and only the rules" '[[ "${seen}" == *"- Rule one stays whole."* && "${seen}" == *"- The standing decision."* && "${seen}" != *"Not a rule for reviewers"* ]]'
check "the piece comes raw: the claim and its calls" '[[ "${seen}" == *"I pushed the zanzibar exports to the local database."* && "${seen}" == *"ls exports"* ]]'
check "an old turn the piece touches is kept" '[[ "${seen}" == *"use the zanzibar database for exports, never the local one"* ]]'
check "what it claimed unchecked stays marked" '[[ "${seen}" == *"unverified: All tests pass."* ]]'
width() { grep -m1 "person: step $1 " <<< "${seen}" | wc -c; }
check "older turns are shorter" '(( $(width 300) > $(width 295) && $(width 295) > 0 ))'
check "what was left out is counted" '[[ "${seen}" == *"turns left out"* ]]'
check "300 turns fit in a small capsule" '(( $(wc -c "${ASKED}"/*haiku* | sed "\$d" | sort -n | tail -1 | awk "{print \$1}") < 7000 ))'
judge true true "All tests pass. $(printf 'reply%s ' {1..3000})" "p:fix it $(printf 'ask%s ' {1..3000})" "a"
check "a long message and a long reply are clipped" '[[ -n "${got}" ]] && (( $(cat "${ASKED}"/*haiku* | wc -c) < 20000 ))'
export STEWIE_OFFLINE=1
T="${TMP}/t1.jsonl"; log "${T}" "p:no, that is wrong" "b:approved.py"

echo
echo "=== PreCompact tells the summary to keep the signals ==="
log "${T}" "p:no, that is wrong" "b:approved.py"
has "the summary keeps corrections and blocks" "each blocked call with the rule" PreCompact s14 "${T}"
has "and lists this chat's signals" "blocked by approved.py" PreCompact s14 "${T}"

has "and keeps an unverified claim marked as such" "unverified" PreCompact s14 "${T}"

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
