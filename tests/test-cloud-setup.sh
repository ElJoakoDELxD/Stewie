#!/usr/bin/env bash

source "$(dirname "$0")/lib.sh"
git clone -q --bare "${STEWIE}" "${TMP}/canon.git"
git -C "${TMP}/canon.git" symbolic-ref HEAD "refs/heads/$(git -C "${STEWIE}" branch --show-current)"
git clone -q --bare "${TMP}/canon.git" "${TMP}/other-canon.git"

setup() {
  (cd "$1" && CLAUDE_CONFIG_DIR="${TMP}/$2/cfg" STEWIE_SETUP_SRC="${TMP}/$2/src" STEWIE_SETUP_DEST="${TMP}/$2/dest" \
    bash "${STEWIE}/tools/cloud-setup.sh" 2>&1)
}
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

W="${TMP}/w1"; mkdir -p "${W}/aaa" "${TMP}/c1"
git init -q "${W}/aab"
git clone -q "${TMP}/canon.git" "${W}/copy"
out1="$(setup "${W}" c1)"; rc1=$?
REPO1="$(cd "${W}/copy" && pwd)"
check "one copy among other folders: it exits 0"           '[[ ${rc1} -eq 0 ]]'
check "the first session-start hook is the canary and every command names the copy" 'hooks_ok "${TMP}/c1/cfg/settings.json" "${REPO1}"'

W="${TMP}/w2"; mkdir -p "${W}" "${TMP}/c2"
git clone -q "${TMP}/canon.git" "${W}/copy"
printf '# PLANTED\n' >> "${W}/copy/.claude/hooks/guard-main.sh"
setup "${W}" c2 >/dev/null
check "the guards come from the origin's default branch, not the checkout" '[[ -f "${TMP}/c2/dest/.claude/hooks/guard-main.sh" ]] && ! grep -q PLANTED "${TMP}/c2/dest/.claude/hooks/guard-main.sh"'

W="${TMP}/w3"; mkdir -p "${W}" "${TMP}/c3"
git clone -q "${TMP}/canon.git" "${W}/copy"
git -C "${W}/copy" remote set-url origin "${TMP}/missing.git"
out3="$(setup "${W}" c3)"; rc3=$?
check "an origin that cannot be cloned: it exits 0"        '[[ ${rc3} -eq 0 ]]'
check "it says the guards could not be installed"          '[[ "${out3}" == *"could not be installed"* ]]'
check "and writes no settings.json"                        '[[ ! -e "${TMP}/c3/cfg/settings.json" ]]'

git -C "${W}/copy" remote set-url origin "${W}/copy"
out3b="$(setup "${W}" c3b)"
check "an origin that is the checkout itself installs nothing" '[[ "${out3b}" == *"could not be installed"* && ! -e "${TMP}/c3b/cfg/settings.json" ]]'
git -C "${W}/copy" remote set-url origin "file://${W}/copy/.git"
out3c="$(setup "${W}" c3c)"
check "nor a file:// origin inside the checkout"            '[[ "${out3c}" == *"could not be installed"* && ! -e "${TMP}/c3c/cfg/settings.json" ]]'
git -C "${W}/copy" config -- remote.origin.url "--upload-pack=touch ${TMP}/pwned"
out3d="$(setup "${W}" c3d)"
check "an origin that looks like an option runs nothing"    '[[ ! -e "${TMP}/pwned" && "${out3d}" == *"could not be installed"* ]]'
printf '[url "%s"]\n\tinsteadOf = https://example.test/Stewie.git\n' "${TMP}/canon.git" > "${TMP}/gitconfig"
git -C "${W}/copy" config -- remote.origin.url "https://example.test/Stewie.git"
out3f="$(GIT_CONFIG_GLOBAL="${TMP}/gitconfig" setup "${W}" c3f)"
check "a remote origin is cloned, not mistaken for a path in the checkout" 'hooks_ok "${TMP}/c3f/cfg/settings.json" "$(cd "${W}/copy" && pwd)"'
git -C "${W}/copy" config -- remote.origin.url "../w3/copy"
out3g="$(setup "${W}" c3g)"
check "a relative path to the checkout itself installs nothing" '[[ "${out3g}" == *"could not be installed"* && ! -e "${TMP}/c3g/cfg/settings.json" ]]'
git -C "${W}/copy" config -- remote.origin.url "copy"
out3h="$(setup "${W}" c3h)"
check "a bare relative origin that is the checkout installs nothing" '[[ "${out3h}" == *"could not be installed"* && ! -e "${TMP}/c3h/cfg/settings.json" ]]'
git -C "${W}/copy" config -- remote.origin.url "x/../copy/.git"
out3i="$(setup "${W}" c3i)"
check "nor does a relative origin that climbs back in"       '[[ "${out3i}" == *"could not be installed"* && ! -e "${TMP}/c3i/cfg/settings.json" ]]'
git -C "${W}/copy" config -- remote.origin.url "git@example.test:Stewie.git"
printf '[url "%s"]\n\tinsteadOf = git@example.test:Stewie.git\n' "${TMP}/canon.git" > "${TMP}/gitconfig2"
out3j="$(GIT_CONFIG_GLOBAL="${TMP}/gitconfig2" setup "${W}" c3j)"
check "an ssh-style origin is cloned, not read as a path" 'hooks_ok "${TMP}/c3j/cfg/settings.json" "$(cd "${W}/copy" && pwd)"'
git -C "${W}/copy" config -- remote.origin.url "${TMP}/canon.git"
mkdir -p "${W}/copy/inner"; git init -q "${W}/copy/inner"; : > "${W}/copy/inner/keep"
out3k="$(cd "${W}" && CLAUDE_CONFIG_DIR="${TMP}/c3k/cfg" STEWIE_SETUP_SRC="${W}/copy/inner" STEWIE_SETUP_DEST="${TMP}/c3k/dest" bash "${STEWIE}/tools/cloud-setup.sh" 2>&1)"
check "a source folder inside the checkout is refused before anything is deleted" '[[ -f "${W}/copy/inner/keep" && "${out3k}" == *"sits inside"* ]]'
rm -rf "${W}/copy/inner"
git -C "${W}/copy" config -- remote.origin.url "${TMP}/canon.git"
mkdir -p "${TMP}/c3e/src"; : > "${TMP}/c3e/src/keep"
out3e="$(setup "${W}" c3e)"
check "a source folder it did not make is left alone"       '[[ -f "${TMP}/c3e/src/keep" && "${out3e}" == *"not a clone this script made"* ]]'

W="${TMP}/w4"; mkdir -p "${W}/aaa" "${TMP}/c4"
git init -q "${W}/plain"
out4="$(setup "${W}" c4)"; rc4=$?
check "no copy of Stewie: it exits 0"                      '[[ ${rc4} -eq 0 ]]'
check "it says no copy was found"                          '[[ "${out4}" == *"no copy of Stewie"* ]]'

W="${TMP}/w5"; mkdir -p "${W}" "${TMP}/c5"
git clone -q "${TMP}/other-canon.git" "${W}/second"
setup "${W}" c5 >/dev/null
REPO5="$(cd "${W}/second" && pwd)"
check "the same script names a second copy"                'hooks_ok "${TMP}/c5/cfg/settings.json" "${REPO5}"'

finish "cloud-setup"
