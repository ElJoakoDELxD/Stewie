#!/usr/bin/env bash

source "$(dirname "$0")/lib.sh"
TOOL="${STEWIE}/tools/bin/skills"
C="${TMP}/catalog.json"
python3 -I - "${STEWIE}/knowledge/skills.tsv" "${C}" <<'PY'
import json, sys
names = [l.split("\t")[0] for l in open(sys.argv[1], encoding="utf-8") if l.strip() and not l.startswith("#") and "\tclaude-plugins-official\t" in l]
json.dump({"plugins": [{"name": n, "source": "./plugins/" + n} for n in names]}, open(sys.argv[2], "w"))
PY
run() { STEWIE_SKILLS_CATALOG="file://${C}" "${TOOL}" "$@"; }
add() {
  python3 -I - "${C}" "$1" "$2" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
src = "./plugins/" + sys.argv[2] if sys.argv[3] == "in" else {"source": "url", "url": "https://github.com/acme/" + sys.argv[2] + ".git"}
d["plugins"].append({"name": sys.argv[2], "description": "does " + sys.argv[2], "source": src})
json.dump(d, open(sys.argv[1], "w"))
PY
}

check "a catalog with nothing new: one line, and 0" 'out="$(run)"; [[ $? -eq 0 && "${out}" == *"none new"* ]]'
check "undecided candidates are named"              'out="$(run)"; [[ "${out}" == *"Candidates the person has not decided"* ]]'
add zz-tool out; add aa-tool in
check "a new entry is named, and exits 1"          'out="$(run)"; [[ $? -eq 1 && "${out}" == *"2 new"* && "${out}" == *"zz-tool"* ]]'
check "entries kept in the catalog come first"   'out="$(run)"; [[ "${out%%zz-tool*}" == *"aa-tool"* ]]'
check "an outside source is marked, with its pin"  'out="$(run)"; [[ "${out}" == *"external, acme/zz-tool, not pinned"* ]]'
check "a name is never called a review"            'out="$(run)"; [[ "${out}" == *"not a review"* && "${out}" == *"malicious-code-review"* ]]'
for i in $(seq 1 12); do add "more-${i}" out; done
check "a long list is cut, and says how to see it" 'out="$(run)"; [[ "${out}" == *"more (tools/bin/skills --all)"* ]]'
check "--all lists every entry"                    'out="$(run --all)"; [[ "${out}" == *"more-12"* && "${out}" != *"--all)"* ]]'
check "a catalog it cannot read: UNVERIFIED and 3" 'out="$(STEWIE_SKILLS_CATALOG="file://${TMP}/none.json" "${TOOL}")"; [[ $? -eq 3 && "${out}" == *"UNVERIFIED"* ]]'
check "the session-start hook says when it did not check" 'out="$(STEWIE_OFFLINE=1 CLAUDE_PROJECT_DIR="${STEWIE}" bash "${STEWIE}/.claude/hooks/skills.sh")"; [[ "${out}" == *"not checked"* ]]'
check "it is wired to SessionStart"                'grep -q "hooks/skills.sh" "${STEWIE}/.claude/settings.json"'
check "a weekly workflow runs the same check"      'grep -q "tools/bin/skills" "${STEWIE}/.github/workflows/skills.yml" && grep -q "schedule:" "${STEWIE}/.github/workflows/skills.yml"'
check "find-skills stays rejected"                 'grep -qP "^find-skills\tvercel-labs/skills\trejected\t" "${STEWIE}/knowledge/skills.tsv"'

finish "skills"
