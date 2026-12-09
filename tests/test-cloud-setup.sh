#!/usr/bin/env bash

source "$(dirname "$0")/lib.sh"
git clone -q --bare "${STEWIE}" "${TMP}/canon.git"
git -C "${TMP}/canon.git" symbolic-ref HEAD "refs/heads/$(git -C "${STEWIE}" branch --show-current)"
git clone -q --bare "${TMP}/canon.git" "${TMP}/other-canon.git"

# setup <work> <case>: runs the script from <work> with a fresh config dir, source and dest
setup() {
  (cd "$1" && CLAUDE_CONFIG_DIR="${TMP}/$2/cfg" STEWIE_SETUP_SRC="${TMP}/$2/src" STEWIE_SETUP_DEST="${TMP}/$2/dest" \
    bash "${STEWIE}/tools/cloud-setup.sh" 2>&1)
}
# hooks_ok <settings> <repo>: first SessionStart hook is the canary and every other command names the repo
hooks_ok() {
  python3 -I - "$1" "$2" <<'PY'
import json, sys
s = json.load(open(sys.argv[1]))
c = [h["command"] for g in s["hooks"].values() for x in g for h in x["hooks"] if h.get("type") == "command"]
first = s["hooks"]["SessionStart"][0]["hooks"][0]["command"]
rest = [x for x in c if "guards are active" not in x]
sys.exit(0 if "guards are active" in first and rest and all(x.startswith("CLAUDE_PROJECT_DIR=" + sys.argv[2] + " ") for x in rest) else 1)
PY
}

# Case 1: one copy among other folders
W="${TMP}/w1"; mkdir -p "${W}/aaa" "${TMP}/c1"
git init -q "${W}/aab"
git clone -q "${TMP}/canon.git" "${W}/copy"
out1="$(setup "${W}" c1)"; rc1=$?
REPO1="$(cd "${W}/copy" && pwd)"
check "one copy among other folders: it exits 0"           '[[ ${rc1} -eq 0 ]]'
check "the first session-start hook is the canary and every command names the copy" 'hooks_ok "${TMP}/c1/cfg/settings.json" "${REPO1}"'

# Case 2: the guards come from the origin, not the checkout
W="${TMP}/w2"; mkdir -p "${W}" "${TMP}/c2"
git clone -q "${TMP}/canon.git" "${W}/copy"
printf '# PLANTED\n' >> "${W}/copy/.claude/hooks/guard-main.sh"
setup "${W}" c2 >/dev/null
check "the guards come from the origin's default branch, not the checkout" '[[ -f "${TMP}/c2/dest/.claude/hooks/guard-main.sh" ]] && ! grep -q PLANTED "${TMP}/c2/dest/.claude/hooks/guard-main.sh"'

# Case 3: an origin that cannot be cloned
W="${TMP}/w3"; mkdir -p "${W}" "${TMP}/c3"
git clone -q "${TMP}/canon.git" "${W}/copy"
git -C "${W}/copy" remote set-url origin "${TMP}/missing.git"
out3="$(setup "${W}" c3)"; rc3=$?
check "an origin that cannot be cloned: it exits 0"        '[[ ${rc3} -eq 0 ]]'
check "it says the guards could not be installed"          '[[ "${out3}" == *"could not be installed"* ]]'
check "and writes no settings.json"                        '[[ ! -e "${TMP}/c3/cfg/settings.json" ]]'

# Case 4: no copy among the checkouts
W="${TMP}/w4"; mkdir -p "${W}/aaa" "${TMP}/c4"
git init -q "${W}/plain"
out4="$(setup "${W}" c4)"; rc4=$?
check "no copy of Stewie: it exits 0"                      '[[ ${rc4} -eq 0 ]]'
check "it says no copy was found"                          '[[ "${out4}" == *"no copy of Stewie"* ]]'

# Case 5: the same script works for another copy, cloned from another origin
W="${TMP}/w5"; mkdir -p "${W}" "${TMP}/c5"
git clone -q "${TMP}/other-canon.git" "${W}/second"
setup "${W}" c5 >/dev/null
REPO5="$(cd "${W}/second" && pwd)"
check "the same script names a second copy"                'hooks_ok "${TMP}/c5/cfg/settings.json" "${REPO5}"'

finish "cloud-setup"
