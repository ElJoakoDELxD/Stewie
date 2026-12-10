#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"

O="${TMP}/origin.git"; W="${TMP}/w"
git init -q --bare -b main "${O}"
git clone -q "${O}" "${W}" 2>/dev/null
cd "${W}" || exit 1
seq 1 20 > f1; seq 1 20 > f2
git add -A && git commit -q -m base && git push -q origin main
branch() { git checkout -q -b "$1" "${2:-main}"; }
branch pr-a; sed -i '2s/.*/a2/' f1; git commit -qam a; git push -q origin pr-a
branch pr-b; sed -i '18s/.*/b18/' f1; echo b > f3; git add -A; git commit -qm b; git push -q origin pr-b
branch pr-c; sed -i '10s/.*/c10/' f2; git commit -qam c; git push -q origin pr-c
branch pr-x; sed -i '2s/.*/x2/' f1; git commit -qam x; git push -q origin pr-x
branch pr-y pr-a; sed -i '2s/.*/y2/' f1; git commit -qam y; git push -q origin pr-y
git checkout -q main
tool="${STEWIE}/tools/stack-batch.sh"
fresh() { git checkout -q main; git reset -q --hard origin/main; }

bash "${tool}" main pr-a pr-b pr-c > "${TMP}/ok.out" 2>&1; rc=$?
check "an ordered batch stacks"                "[[ ${rc} -eq 0 ]] && grep -q '^ok  batch/combined' '${TMP}/ok.out'"
check "files in common make one group"         "grep -q 'share files.*pr-a pr-b' '${TMP}/ok.out' && grep -q 'independent.*pr-c' '${TMP}/ok.out'"
check "a stacked head holds the one before"    "git merge-base --is-ancestor stack/pr-a stack/pr-b"
check "an independent head does not"           "! git merge-base --is-ancestor stack/pr-a stack/pr-c"
check "every update is a fast-forward push"    "for b in pr-a pr-b pr-c; do git merge-base --is-ancestor origin/\${b} stack/\${b} || exit 1; done"
check "no push uses force"                     "grep -q 'git push origin stack/pr-b:pr-b' '${TMP}/ok.out' && ! grep -q -e 'force' -e ' -f ' '${TMP}/ok.out'"
check "it pushes nothing itself"               "[[ \$(git ls-remote '${O}' 'stack/*' | wc -l) -eq 0 ]]"

fresh
check "squashing in order leaves each next one mergeable" "for b in pr-a pr-b pr-c; do git merge -q --squash stack/\${b} >/dev/null 2>&1 && git commit -qm squashed-\${b} || exit 1; done"
check "the merged tree is the combined state"  "git diff --quiet HEAD batch/combined"

fresh
bash "${tool}" main pr-a pr-x > "${TMP}/bad.out" 2>&1; rc=$?
check "a real conflict stops the stack"        "[[ ${rc} -ne 0 ]] && grep -q 'CONFLICT  pr-x' '${TMP}/bad.out' && grep -q 'f1' '${TMP}/bad.out'"
check "it leaves no merge half done"           "[[ ! -f .git/MERGE_HEAD ]]"

fresh
bash "${tool}" main pr-a pr-y > "${TMP}/y.out" 2>&1; rc=$?
check "a pull request that edits an earlier one's lines is caught before the merge" "[[ ${rc} -ne 0 ]] && grep -q 'SQUASH CONFLICT  pr-y' '${TMP}/y.out'"
check "the combined branch is left clean"      "git diff --quiet && [[ ! -f .git/MERGE_HEAD ]]"
fresh
check "a squash of the first leaves the stacked one in conflict" "git merge -q --squash origin/pr-a >/dev/null 2>&1 && git commit -qm 'squashed a' && ! git merge -q --squash origin/pr-y >/dev/null 2>&1"
git reset -q --hard origin/main
check "a merge commit of the first leaves it mergeable"         "git merge -q --no-ff -m a origin/pr-a >/dev/null 2>&1 && git merge -q --squash origin/pr-y >/dev/null 2>&1"

fresh
echo dirty >> f1
bash "${tool}" main pr-a pr-b > "${TMP}/dirty.out" 2>&1; rc=$?
check "a dirty tree is refused"                "[[ ${rc} -ne 0 ]] && grep -q 'not clean' '${TMP}/dirty.out'"

finish "stack-batch"
