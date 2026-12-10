#!/usr/bin/env bash

set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib/chat.sh"
session_id="" transcript_path="" active=""
eval "$(python3 -I -c '
import json, shlex, sys
d = json.load(sys.stdin)
for k in ("session_id", "transcript_path"):
    print("%s=%s" % (k, shlex.quote(str(d.get(k) or ""))))
print("active=%s" % ("yes" if d.get("stop_hook_active") is True else ""))
' 2>/dev/null)" || exit 0
[[ -z "${active}" ]] || exit 0
cd "${CLAUDE_PROJECT_DIR:-$PWD}" 2>/dev/null || exit 0
root="$(stewie_root)"
agent="$(stewie_attached "${root}")"
[[ -n "${agent}" ]] || exit 0
transcript="$(stewie_transcript "${transcript_path}")"
stewie_identity "${root}" "${transcript}" "${session_id}"
[[ "${STEWIE_AGENT}" == "${agent}" ]] || exit 0
file="$(stewie_agent_file "${root}" "${agent}")"
awk '/^---[[:space:]]*$/{f++; next} f==1 && /^learning-review:[[:space:]]*on[[:space:]]*$/{found=1} END{exit !found}' "${file}" 2>/dev/null || exit 0

python3 -I - "${transcript}" <<'PY' 2>/dev/null || exit 0
import json, sys
due = False
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    if '"kind":"human"' not in line and '"Agent"' not in line:
        continue
    try:
        r = json.loads(line)
    except ValueError:
        continue
    if (r.get("origin") or {}).get("kind") == "human" and r.get("type") in ("user", "attachment"):
        due = True
    elif r.get("type") == "assistant" and isinstance((r.get("message") or {}).get("content"), list):
        for b in r["message"]["content"]:
            if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "Agent" \
                    and str((b.get("input") or {}).get("description", "")).startswith("Learning review"):
                due = False
sys.exit(0 if due else 1)
PY
reason="Learning review due (learning.sh): before you finish, launch one Agent call whose description starts with \"Learning review\", on the supervisor tier, read-only, in the background, telling it to follow ${root}/.claude/hooks/learning.md on the transcript ${transcript}, with the agent's rules in ${file} and ${root}/.agent/memory/core.md. When it answers, judge each item, and propose to the person in plain words the ones worth adopting, each with its reason; adopt none before they agree."
python3 -I -c 'import json, sys; print(json.dumps({"decision": "block", "reason": sys.argv[1]}))' "${reason}"
