#!/usr/bin/env bash

source "$(dirname "$0")/lib.sh"
D="${TMP}/opt"; C="${TMP}/cfg"; S="${C}/settings.json"
mkdir -p "${C}"; printf '{"theme": "dark", "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "echo mine"}]}]}}\n' > "${S}"
out="$(CLAUDE_CONFIG_DIR="${C}" "${STEWIE}/tools/bin/install-hooks" "${D}")"
q() { python3 -I -c "import json,sys; s=json.load(open(sys.argv[1])); $1" "${S}" "${D}" "${STEWIE}"; }

check "it reports what it installed"               '[[ "${out}" == "install-hooks: "*" hooks from "* ]]'
check "other user settings are kept"               'q "sys.exit(0 if s[\"theme\"] == \"dark\" else 1)"'
check "the person's own hooks are kept"            'q "sys.exit(0 if any(h.get(\"command\")==\"echo mine\" for x in s[\"hooks\"][\"Stop\"] for h in x[\"hooks\"]) else 1)"'
check "the first session-start hook is the canary" 'q "h=s[\"hooks\"][\"SessionStart\"][0][\"hooks\"][0][\"command\"]; sys.exit(0 if \"guards are active\" in h else 1)"'
check "no command runs from the editable checkout" 'q "c=[h[\"command\"] for g in s[\"hooks\"].values() for x in g for h in x[\"hooks\"] if h[\"type\"]==\"command\"]; sys.exit(0 if c and not any(\"CLAUDE_PROJECT_DIR\\\"\" in x or sys.argv[3] + \"/.claude\" in x for x in c) and all(sys.argv[2] + \"/.claude/hooks/\" in x for x in c if x != \"echo mine\" and \"guards are active\" not in x) else 1)"'
check "the tools and the harness list come with them" '[[ -x "${D}/tools/bin/header" && -x "${D}/tools/bin/memory" && -f "${D}/knowledge/harness.tsv" && ! -e "${D}/.claude/hooks/lib/__pycache__" ]]'
check "an installed hook runs the installed tools" 'printf "%s" "{\"hook_event_name\":\"UserPromptSubmit\",\"prompt\":\"x\"}" | CLAUDE_PROJECT_DIR="${STEWIE}" TS_ZONE=UTC bash "${D}/.claude/hooks/header.sh" 2>/dev/null | grep -q .'
root_of() { env ${1:+STEWIE_REPO="$1"} python3 -I -c 'import importlib.util as u, sys; s = u.spec_from_file_location("m", sys.argv[1]); m = u.module_from_spec(s); s.loader.exec_module(m); print(m.ROOT)' "${D}/.claude/hooks/lib/memory.py" 2>/dev/null; }
check "memory is read from the repository, not the install" '[[ "$(root_of "${STEWIE}")" == "$(cd "${STEWIE}" && pwd -P)" && "$(root_of "")" == "$(cd "${D}" && pwd -P)" ]]'

check "every command names the repository"        'q "c=[h[\"command\"] for g in s[\"hooks\"].values() for x in g for h in x[\"hooks\"] if h[\"type\"]==\"command\" and h[\"command\"]!=\"echo mine\" and \"guards are active\" not in h[\"command\"]]; sys.exit(0 if all(x.startswith(\"CLAUDE_PROJECT_DIR=\" + sys.argv[3]) for x in c) else 1)"'
check "the gatekeepers are carried over"           'q "a=lambda d: sum(1 for g in d[\"hooks\"].values() for x in g for h in x[\"hooks\"] if h[\"type\"]==\"agent\"); sys.exit(0 if a(s) == a(json.load(open(sys.argv[3] + \"/.claude/settings.json\"))) > 0 else 1)"'
check "failure policies are carried over"          'q "sys.exit(0 if sum(1 for g in s[\"hooks\"].values() for x in g for h in x[\"hooks\"] if h.get(\"onFailure\")==\"block\") == 2 else 1)"'
check "the guards learn where they are installed"  'q "sys.exit(0 if s[\"env\"][\"STEWIE_GUARDS\"] == sys.argv[2] else 1)"'
check "the installed scripts are read-only"        '[[ ! -w "${D}/.claude/hooks/guard-harness.sh" || ${EUID} -eq 0 ]] && ! [[ "$(stat -c %A "${D}/.claude/hooks/guard-harness.sh")" == *w* ]]'
cmd="$(q "print(next(h[\"command\"] for x in s[\"hooks\"][\"PreToolUse\"] for h in x[\"hooks\"] if \"guard-harness\" in h.get(\"command\",\"\")))")"
check "an installed guard runs and blocks"         'printf "%s" "{\"tool_name\":\"Edit\",\"tool_input\":{\"file_path\":\"${D}/.claude/hooks/x\"},\"cwd\":\"/tmp\"}" | STEWIE_GUARDS="${D}" bash -c "${cmd}" >/dev/null 2>&1; [[ $? -eq 2 ]]'
check "installing again replaces the copy"         'CLAUDE_CONFIG_DIR="${C}" "${STEWIE}/tools/bin/install-hooks" "${D}" >/dev/null && [[ -f "${D}/.claude/hooks/guard-main.sh" ]]'

out2="$(CLAUDE_CONFIG_DIR="${C}" "${STEWIE}/tools/bin/install-hooks" --repo /work/Stewie "${D}")"
check "a fresh clone installs for the thread's checkout" 'q "c=[h[\"command\"] for g in s[\"hooks\"].values() for x in g for h in x[\"hooks\"] if h[\"type\"]==\"command\" and h[\"command\"]!=\"echo mine\" and \"guards are active\" not in h[\"command\"]]; sys.exit(0 if all(x.startswith(\"CLAUDE_PROJECT_DIR=/work/Stewie STEWIE_REPO=/work/Stewie \") for x in c) else 1)"'

check "installing twice does not double the hooks" 'q "c=[h.get(\"command\",\"\") for g in s[\"hooks\"].values() for x in g for h in x[\"hooks\"]]; sys.exit(0 if sum(\"guards are active\" in x for x in c) == 1 and c.count(\"echo mine\") == 1 else 1)"'
mkdir -p "${TMP}/home/keep"; : > "${TMP}/home/keep/file"
check "a folder it did not make is left alone"    '! CLAUDE_CONFIG_DIR="${C}" "${STEWIE}/tools/bin/install-hooks" "${TMP}/home" >/dev/null 2>&1 && [[ -f "${TMP}/home/keep/file" ]]'

P="${TMP}/pinned"; git init -q "${P}"; git -C "${P}" remote add origin https://github.com/o/r.git
CLAUDE_CONFIG_DIR="${C}" "${STEWIE}/tools/bin/install-hooks" --repo "${P}" "${D}" >/dev/null
check "the repository of the checkout is written beside the guards" '[[ "$(cat "${D}/.stewie-repo")" == "o/r" ]] && ! [[ "$(stat -c %A "${D}/.stewie-repo")" == *w* ]]'
git -C "${P}" remote set-url origin https://example.com/o/r
CLAUDE_CONFIG_DIR="${C}" "${STEWIE}/tools/bin/install-hooks" --repo "${P}" "${D}" >/dev/null
check "no repository is written when the origin is not GitHub's" '[[ ! -e "${D}/.stewie-repo" ]]'
git -C "${P}" remote set-url origin http://local_proxy@127.0.0.1:4455/git/Own/Repo
CLAUDE_CONFIG_DIR="${C}" "${STEWIE}/tools/bin/install-hooks" --repo "${P}" "${D}" >/dev/null
check "a cloud thread's loopback origin is read" '[[ "$(cat "${D}/.stewie-repo")" == "Own/Repo" ]]'

chmod -R u+w "${D}"
finish "install-hooks"
