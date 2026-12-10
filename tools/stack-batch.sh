#!/usr/bin/env bash

set -uo pipefail
(( $# >= 2 )) || { echo "usage: stack-batch.sh BASE BRANCH... (BRANCH in merge order; refs are read from origin)"; exit 2; }
base="$1"; shift
branches=("$@")
[[ -z "$(git status --porcelain --untracked-files=no)" ]] || { echo "FAIL  the working tree is not clean"; exit 1; }
git fetch -q origin "${base}" "${branches[@]}" || { echo "FAIL  fetch from origin failed"; exit 1; }

declare -a files group
for i in "${!branches[@]}"; do
  b="${branches[i]}"
  files[${i}]="$(git diff --name-only "$(git merge-base "origin/${base}" "origin/${b}")" "origin/${b}")" || exit 1
  group[${i}]="${i}"
done
changed=1
while (( changed )); do
  changed=0
  for i in "${!branches[@]}"; do
    for j in "${!branches[@]}"; do
      (( j > i )) && [[ "${group[i]}" != "${group[j]}" ]] || continue
      if [[ -n "$(comm -12 <(sort <<< "${files[i]}") <(sort <<< "${files[j]}"))" ]]; then
        from="${group[j]}"; to="${group[i]}"
        for k in "${!branches[@]}"; do [[ "${group[k]}" == "${from}" ]] && group[k]="${to}"; done
        changed=1
      fi
    done
  done
done

pushes=(); tips=(); n=0
for g in "${!branches[@]}"; do
  members=()
  for i in "${!branches[@]}"; do [[ "${group[i]}" == "${g}" ]] && members+=("${branches[i]}"); done
  (( ${#members[@]} )) || continue
  n=$((n + 1))
  if (( ${#members[@]} == 1 )); then echo "group ${n}  independent (merge in parallel): ${members[*]}"
  else echo "group ${n}  share files (merge in this order): ${members[*]}"; fi
  prev="origin/${base}"
  for b in "${members[@]}"; do
    old="$(git rev-parse "origin/${b}")" || exit 1
    git checkout -q -B "stack/${b}" "${old}" || exit 1
    if ! git rebase -q "${prev}" >/dev/null 2>&1; then
      echo "CONFLICT  ${b} does not rebase on ${prev}:"
      git diff --name-only --diff-filter=U | sed 's/^/  /'
      git rebase --abort
      echo "Resolve ${b} by hand; its head will need a new review."
      exit 1
    fi
    echo "ok  ${b}: ${old:0:7} -> $(git rev-parse --short=7 HEAD)"
    pushes+=("git push --force-with-lease=${b}:${old} origin stack/${b}:${b}")
    prev="stack/${b}"
  done
  tips+=("${prev}")
done

git checkout -q -B batch/combined "origin/${base}" || exit 1
for t in "${tips[@]}"; do
  git merge -q --no-edit "${t}" >/dev/null 2>&1 || { echo "COMBINED CONFLICT  at ${t}"; git merge --abort; exit 1; }
done
echo "ok  batch/combined holds every group on ${base}: run tests/run.sh, tests/sizes.sh and tests/lint.sh there"
echo "Push (groups in any order, each group in order); each new head needs CI and a CLEAN malicious-code-review:"
printf '  %s\n' "${pushes[@]}"
