#!/usr/bin/env bash

source "$(dirname "$0")/lib.sh"
TOOL="${STEWIE}/tools/bin/harness"
D="${TMP}/docs"; B="${TMP}/bin"; mkdir -p "${D}" "${B}"
python3 -I - "${STEWIE}/knowledge/harness.tsv" "${D}" <<'PY'
import os, sys
for line in open(sys.argv[1], encoding="utf-8"):
    if line.strip() and not line.startswith("#"):
        key, page, quote, _ = line.rstrip("\n").split("\t")
        if page != "-":
            with open(os.path.join(sys.argv[2], page + ".md"), "a", encoding="utf-8") as f:
                f.write("intro\n" + quote.replace(" ", "\n  ", 1) + "\nmore\n")
PY
fake() { printf '#!/usr/bin/env bash\necho "%s (Claude Code)"\n' "$1" > "${B}/claude"; chmod +x "${B}/claude"; }
run() { STEWIE_DOCS_BASE="file://${D}/" PATH="${B}:${PATH}" "${TOOL}"; }

fake 9.9.9
check "every quote still on its page, a recent Claude Code: silent and 0" 'out="$(run)"; [[ $? -eq 0 && -z "${out}" ]]'
sed -i 's/Blocks the tool call/Warns about the tool call/' "${D}/hooks.md"
check "a quote that left its page is named, with its guard, and exits 1" 'out="$(run)"; [[ $? -eq 1 && "${out}" == *"CHANGED  exit2"* && "${out}" == *"every command guard"* ]]'
check "and the undocumented assumptions are listed"   'out="$(run)"; [[ "${out}" == *"record-format"* && "${out}" == *"agent-failure"* ]]'
sed -i 's/Warns about the tool call/Blocks the tool call/' "${D}/hooks.md"
fake 2.1.200
check "an older Claude Code than onFailure needs is named" 'out="$(run)"; [[ $? -eq 1 && "${out}" == *"older than 2.1.295"* ]]'
fake 9.9.9; mv "${D}/skills.md" "${TMP}/skills.md"
check "a page it cannot read: UNVERIFIED and 3, never silent" 'out="$(run)"; [[ $? -eq 3 && "${out}" == *"UNVERIFIED"* && "${out}" == *"skills"* ]]'
mv "${TMP}/skills.md" "${D}/skills.md"; rm "${B}/claude"
check "no claude to ask: the version is unverified, not assumed" 'out="$(PATH="${B}:/usr/bin:/bin" STEWIE_DOCS_BASE="file://${D}/" "${TOOL}")"; [[ $? -eq 3 && "${out}" == *"version"* ]]'
check "the session-start hook says when it did not check" 'out="$(STEWIE_OFFLINE=1 CLAUDE_PROJECT_DIR="${STEWIE}" bash "${STEWIE}/.claude/hooks/harness.sh")"; [[ "${out}" == *"not checked"* ]]'
check "it is wired to SessionStart"                   'grep -q "hooks/harness.sh" "${STEWIE}/.claude/settings.json"'
check "a daily workflow runs the same check"          'grep -q "tools/bin/harness" "${STEWIE}/.github/workflows/harness.yml" && grep -q "schedule:" "${STEWIE}/.github/workflows/harness.yml"'

finish "harness"
