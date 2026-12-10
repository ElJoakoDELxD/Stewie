#!/usr/bin/env bash

set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib/chat.sh"
root="${CLAUDE_PROJECT_DIR:-$(stewie_root)}"
if [[ "${STEWIE_OFFLINE:-0}" == "1" ]]; then
  echo "Skill discovery: not checked (offline)."
  exit 0
fi
stewie_timeout 12 "${root}/tools/bin/skills" 2>/dev/null
[[ $? -eq 124 ]] && echo "Skill discovery: UNVERIFIED, the check did not finish."
exit 0
