#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"

R="${TMP}/repo"
git init -q -b main "${R}"
cp -R "${STEWIE}/tools" "${STEWIE}/tests" "${R}/"
mkdir "${R}/changelog.d"
printf '# Changelog\n\nOne entry per release.\n\n## Unreleased\n\nOld note.\n' > "${R}/CHANGELOG.md"
printf '%s\n' '---' 'start: +0' 'words: +0' '---' 'Base.' > "${R}/changelog.d/zero.md"
sed -i 's/^BASE_START=.*/BASE_START=1000/; s/^BASE_WORDS=.*/BASE_WORDS=5000/' "${R}/tests/sizes.sh"
git -C "${R}" add -A && git -C "${R}" commit -q -m base
frag() { printf '%s\n' '---' "start: $2" "words: $3" '---' "$4" > "${R}/changelog.d/$1.md"; }
fr() { python3 -I "${R}/tools/fragments.py" "$@"; }

for n in a b; do
  git -C "${R}" checkout -q -b "pr-${n}" main
  frag "pr-${n}" "+10" "-3" "Note ${n}. Path \\d and \\1."
  git -C "${R}" add -A && git -C "${R}" commit -q -m "pr ${n}"
done
git -C "${R}" checkout -q main
check "first pull request merges"  "git -C '${R}' merge -q --no-ff -m a pr-a"
check "second pull request merges" "git -C '${R}' merge -q --no-ff -m b pr-b"
check "totals add the fragments"   "[[ \"\$(fr totals)\" == '20 -6' ]]"

printf 'no header\n' > "${R}/changelog.d/bad.md"
check "a malformed fragment fails"  "! fr totals >/dev/null 2>&1"
rm "${R}/changelog.d/bad.md"

check "release needs X.Y.Z"         "! fr release 1.0 >/dev/null 2>&1"
check "release runs"                "fr release 1.2.3"
check "the heading is the version"  "grep -qx '## 1.2.3' '${R}/CHANGELOG.md' && ! grep -q Unreleased '${R}/CHANGELOG.md'"
check "new notes precede old ones"  "[[ \"\$(grep -n -E 'Note a|Old note' '${R}/CHANGELOG.md' | cut -d: -f2 | tr '\n' ' ')\" == 'Note a. Path \\d and \\1. Old note. ' ]]"
check "the bases moved"             "grep -qx 'BASE_START=1020' '${R}/tests/sizes.sh' && grep -qx 'BASE_WORDS=4994' '${R}/tests/sizes.sh'"
check "the fragments are gone"      "[[ -z \"\$(ls '${R}/changelog.d')\" ]]"

check "sizes.sh adds the fragments to its bases" "grep -q 'fragments.py totals' '${STEWIE}/tests/sizes.sh' && grep -q '^BASE_START=' '${STEWIE}/tests/sizes.sh'"
check "sizes.sh does not count changelog.d"     "grep -q 'changelog' '${STEWIE}/tests/sizes.sh'"
check "no pull request edits shared lines: sizes.sh holds no MAX_START literal" "! grep -qE '^(MAX_START|BUDGET_WORDS)=[0-9]' '${STEWIE}/tests/sizes.sh'"

finish "fragments"
