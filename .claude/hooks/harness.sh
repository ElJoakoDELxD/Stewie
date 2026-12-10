#!/usr/bin/env bash

set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib/chat.sh"
bin="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/tools/bin"
if [[ "${STEWIE_OFFLINE:-0}" == "1" ]]; then
  echo "Claude Code documentation: not checked (offline). Say so before relying on a guard."
  exit 0
fi
out="$(stewie_timeout 15 "${bin}/harness" 2>/dev/null)"
case $? in
  0) echo "Claude Code documentation: checked against knowledge/harness.tsv, unchanged." ;;
  1|3) [[ -n "${out}" ]] && printf '%s\n' "${out}" || echo "Claude Code documentation: UNVERIFIED. Tell the person before other work." ;;
  *) echo "Claude Code documentation: UNVERIFIED, the check did not finish. Tell the person before other work." ;;
esac
exit 0
