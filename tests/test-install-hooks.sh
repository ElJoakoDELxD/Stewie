#!/usr/bin/env bash

source "$(dirname "$0")/lib.sh"
D="${TMP}/opt"; C="${TMP}/cfg"; S="${C}/settings.json"
mkdir -p "${C}"; printf '{"theme": "dark", "hooks": {"Stop": []}}\n' > "${S}"
out="$(CLAUDE_CONFIG_DIR="${C}" "${STEWIE}/tools/bin/install-hooks" "${D}")"
q() { python3 -I -c "import json,sys; s=json.load(open(sys.argv[1])); $1" "${S}" "${D}" "${STEWIE}"; }

check "it reports what it installed"               '[[ "${out}" == "install-hooks: "*" hooks from "* ]]'
check "other user settings are kept"               'q "sys.exit(0 if s[\"theme\"] == \"dark\" else 1)"'
check "the first session-start hook is the canary" 'q "h=s[\"hooks\"][\"SessionStart\"][0][\"hooks\"][0][\"command\"]; sys.exit(0 if \"guards are active\" in h else 1)"'
check "no command runs from the editable checkout" 'q "c=[h[\"command\"] for g in s[\"hooks\"].values() for x in g for h in x[\"hooks\"] if h[\"type\"]==\"command\"]; sys.exit(0 if c and not any(\".claude/hooks\" in x for x in c) and all(sys.argv[2] in x for x in c[1:]) else 1)"'
check "every command names the repository"        'q "c=[h[\"command\"] for g in s[\"hooks\"].values() for x in g for h in x[\"hooks\"] if h[\"type\"]==\"command\"][1:]; sys.exit(0 if all(x.startswith(\"CLAUDE_PROJECT_DIR=\" + sys.argv[3]) for x in c) else 1)"'
check "the gatekeepers are carried over"           'q "a=lambda d: sum(1 for g in d[\"hooks\"].values() for x in g for h in x[\"hooks\"] if h[\"type\"]==\"agent\"); sys.exit(0 if a(s) == a(json.load(open(sys.argv[3] + \"/.claude/settings.json\"))) > 0 else 1)"'
check "failure policies are carried over"          'q "sys.exit(0 if sum(1 for g in s[\"hooks\"].values() for x in g for h in x[\"hooks\"] if h.get(\"onFailure\")==\"block\") == 2 else 1)"'
check "the guards learn where they are installed"  'q "sys.exit(0 if s[\"env\"][\"STEWIE_GUARDS\"] == sys.argv[2] else 1)"'
check "the installed scripts are read-only"        '[[ ! -w "${D}/hooks/guard-harness.sh" || ${EUID} -eq 0 ]] && ! [[ "$(stat -c %A "${D}/hooks/guard-harness.sh")" == *w* ]]'
cmd="$(q "print(next(h[\"command\"] for x in s[\"hooks\"][\"PreToolUse\"] for h in x[\"hooks\"] if \"guard-harness\" in h.get(\"command\",\"\")))")"
check "an installed guard runs and blocks"         'printf "%s" "{\"tool_name\":\"Edit\",\"tool_input\":{\"file_path\":\"${D}/hooks/x\"},\"cwd\":\"/tmp\"}" | STEWIE_GUARDS="${D}" bash -c "${cmd}" >/dev/null 2>&1; [[ $? -eq 2 ]]'
check "installing again replaces the copy"         'CLAUDE_CONFIG_DIR="${C}" "${STEWIE}/tools/bin/install-hooks" "${D}" >/dev/null && [[ -f "${D}/hooks/guard-main.sh" ]]'

out2="$(CLAUDE_CONFIG_DIR="${C}" "${STEWIE}/tools/bin/install-hooks" --repo /work/Stewie "${D}")"
check "a fresh clone installs for the thread's checkout" 'q "c=[h[\"command\"] for g in s[\"hooks\"].values() for x in g for h in x[\"hooks\"] if h[\"type\"]==\"command\"][1:]; sys.exit(0 if all(x.startswith(\"CLAUDE_PROJECT_DIR=/work/Stewie \") for x in c) else 1)"'

chmod -R u+w "${D}"
finish "install-hooks"
