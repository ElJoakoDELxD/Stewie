#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"

O="${TMP}/origin.git"; W="${TMP}/w"
git init -q --bare -b main "${O}"
git clone -q "${O}" "${W}" 2>/dev/null
cd "${W}" || exit 1
seq 1 20 > f1; seq 1 20 > f2
git add -A && git commit -q -m base && git push -q origin main
branch() { git checkout -q -b "$1" main; }
branch pr-a; sed -i '2s/.*/a2/' f1; git commit -qam a; git push -q origin pr-a
branch pr-b; sed -i '18s/.*/b18/' f1; echo b > f3; git add -A; git commit -qm b; git push -q origin pr-b
branch pr-c; sed -i '10s/.*/c10/' f2; git commit -qam c; git push -q origin pr-c
branch pr-x; sed -i '2s/.*/x2/' f1; git commit -qam x; git push -q origin pr-x
git checkout -q main
tool="${STEWIE}/tools/stack-batch.sh"

bash "${tool}" main pr-a pr-b pr-c > "${TMP}/ok.out" 2>&1
check "an ordered batch stacks"               "[[ \$? -eq 0 ]] && grep -q '^ok  pr-c' '${TMP}/ok.out'"
check "a stacked head holds the one before"   "git merge-base --is-ancestor stack/pr-a stack/pr-b"
check "an independent head stands on the base" "! git merge-base --is-ancestor stack/pr-a stack/pr-c && git merge-base --is-ancestor origin/main stack/pr-c"
check "it prints a lease push for each"       "[[ \$(grep -c 'force-with-lease' '${TMP}/ok.out') -eq 3 ]]"
check "files in common make one group, others stand alone" "grep -q 'share files.*pr-a pr-b' '${TMP}/ok.out' && grep -q 'independent.*pr-c' '${TMP}/ok.out'"
check "the combined state is built"            "grep -q '^ok  batch/combined' '${TMP}/ok.out' && git cat-file -e batch/combined:f3 && git show batch/combined:f2 | grep -qx c10"
check "it pushes nothing itself"              "[[ \$(git ls-remote '${O}' 'stack/*' | wc -l) -eq 0 ]]"

git checkout -q main
git merge -q --squash origin/pr-a >/dev/null 2>&1; git commit -qm a-squashed
check "squashing the first leaves the second mergeable" "git merge -q --squash stack/pr-b >/dev/null 2>&1 && git commit -qm b-squashed"
check "and the third"                          "git merge -q --squash stack/pr-c >/dev/null 2>&1 && git commit -qm c-squashed"
check "the merged tree is the combined state" "git diff --quiet HEAD batch/combined"

git checkout -q main; git reset -q --hard origin/main
bash "${tool}" main pr-a pr-x > "${TMP}/bad.out" 2>&1
check "a real conflict stops the stack"       "[[ \$? -ne 0 ]] && grep -q 'CONFLICT  pr-x' '${TMP}/bad.out' && grep -q 'f1' '${TMP}/bad.out'"
check "it leaves no rebase half done"         "[[ ! -d .git/rebase-merge && ! -d .git/rebase-apply ]]"

echo dirty >> f1
bash "${tool}" main pr-a pr-b > "${TMP}/dirty.out" 2>&1
check "a dirty tree is refused"               "[[ \$? -ne 0 ]] && grep -q 'not clean' '${TMP}/dirty.out'"

finish "stack-batch"
