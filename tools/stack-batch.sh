#!/usr/bin/env bash

set -uo pipefail
(( $# >= 2 )) || { echo "usage: stack-batch.sh BASE BRANCH... (BRANCH in merge order; refs are read from origin)"; exit 2; }
base="$1"; shift
[[ -z "$(git status --porcelain --untracked-files=no)" ]] || { echo "FAIL  the working tree is not clean"; exit 1; }
git fetch -q origin "${base}" "$@" || { echo "FAIL  fetch from origin failed"; exit 1; }
prev="origin/${base}"
pushes=()
for b in "$@"; do
  old="$(git rev-parse "origin/${b}")" || exit 1
  git checkout -q -B "stack/${b}" "${old}" || exit 1
  if ! git rebase -q "${prev}" >/dev/null 2>&1; then
    echo "CONFLICT  ${b} does not rebase on ${prev}:"
    git diff --name-only --diff-filter=U | sed 's/^/  /'
    git rebase --abort
    echo "Stacked so far: ${pushes[*]:-none}. Resolve ${b} by hand; its head will need a new review."
    exit 1
  fi
  new="$(git rev-parse HEAD)"
  if [[ "$(git diff "${prev}" HEAD | git patch-id --stable | cut -d' ' -f1)" == "$(git diff "$(git merge-base "origin/${base}" "${old}")" "${old}" | git patch-id --stable | cut -d' ' -f1)" ]]; then
    kind="same change"
  else
    kind="changed by an earlier pull request in the stack"
  fi
  echo "ok  ${b}: ${old:0:7} -> ${new:0:7} (${kind})"
  pushes+=("git push --force-with-lease=${b}:${old} origin stack/${b}:${b}")
  prev="stack/${b}"
done
echo "Push in order; each new head needs CI and a CLEAN malicious-code-review before the approval:"
printf '  %s\n' "${pushes[@]}"
