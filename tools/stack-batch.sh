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

pushes=(); order=(); n=0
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
    if ! git merge -q --no-edit "${prev}" >/dev/null 2>&1; then
      echo "CONFLICT  ${b} does not merge with ${prev}:"
      git diff --name-only --diff-filter=U | sed 's/^/  /'
      git merge --abort
      echo "Resolve ${b} by hand in a merge commit; its head will need a new review."
      exit 1
    fi
    new="$(git rev-parse HEAD)"
    if [[ "${new}" == "${old}" ]]; then echo "ok  ${b}: no change"
    else echo "ok  ${b}: ${old:0:7} -> ${new:0:7} (merge commit, a plain push)"; pushes+=("git push origin stack/${b}:${b}"); fi
    order+=("stack/${b}")
    prev="stack/${b}"
  done
done

git checkout -q -B batch/combined "origin/${base}" || exit 1
for t in "${order[@]}"; do
  if ! git merge -q --squash "${t}" >/dev/null 2>&1; then
    echo "SQUASH CONFLICT  ${t#stack/} cannot be squash-merged after the pull requests before it:"
    git diff --name-only --diff-filter=U | sed 's/^/  /'
    git reset -q --hard
    echo "It edits lines that an earlier pull request in the batch changed. Fold it into one pull request with them, or merge that stack with merge commits."
    exit 1
  fi
  GIT_AUTHOR_NAME=stack-batch GIT_AUTHOR_EMAIL=stack-batch@invalid GIT_COMMITTER_NAME=stack-batch GIT_COMMITTER_EMAIL=stack-batch@invalid \
    git commit -q --allow-empty -m "batch squash ${t#stack/}" || exit 1
done
echo "ok  batch/combined holds every pull request squash-merged in order: run tests/run.sh, tests/sizes.sh and tests/lint.sh there"
(( ${#pushes[@]} )) && { echo "Push (plain pushes only); each new head needs CI and a CLEAN malicious-code-review:"; printf '  %s\n' "${pushes[@]}"; }
exit 0
