#!/usr/bin/env bash

set -uo pipefail
here="$(dirname "${BASH_SOURCE[0]}")"
source "${here}/lib/command.sh"
source "${here}/lib/chat.sh"

input="$(cat)"
tool="" cwd="" path="" command=""
eval "$(printf '%s' "${input}" | python3 -I -c '
import json, shlex, sys
d = json.load(sys.stdin)
ti = d.get("tool_input") or {}
for k, v in (("tool", d.get("tool_name", "")), ("cwd", d.get("cwd", "")),
             ("path", ti.get("file_path") or ti.get("notebook_path") or ""),
             ("command", ti.get("command", ""))):
    print("%s=%s" % (k, shlex.quote(v or "")))
' 2>/dev/null)" || exit 0
cwd="${cwd:-$PWD}"
root="$(cd "${cwd}" 2>/dev/null && stewie_root)"; root="${root:-$(stewie_root)}"
branch="$(git -C "${root}" branch --show-current 2>/dev/null)"
deny() { echo "BLOCKED by guard-main.sh: $1" >&2; exit 2; }

case "${tool}" in
  Write|Edit|MultiEdit|NotebookEdit)
    [[ -n "${path}" ]] || exit 0
    abs="$(python3 -I -c 'import os,sys; print(os.path.realpath(os.path.join(sys.argv[1], sys.argv[2])))' "${cwd}" "${path}")"
    dir="${abs}"; while [[ ! -d "${dir}" && "${dir}" != / ]]; do dir="$(dirname "${dir}")"; done
    common="$(git -C "${dir}" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)"
    [[ -n "${common}" && "${common%/.git}" != "${common}" ]] || exit 0
    real="$(cd "${common%/.git}" && pwd -P)"
    [[ "$(git -C "${real}" branch --show-current 2>/dev/null)" == "main" ]] || exit 0
    if [[ "${abs}" == "${real}" || "${abs}" == "${real}"/* ]] && [[ "${abs}" != "${real}/.agent/"* ]]; then
      deny "main is read-only. Write in .agent/, your agent's branch; a change to the template goes on another branch, by a pull request the custodian merges on the person's yes."
    fi
    exit 0 ;;
  Bash) ;;
  *) exit 0 ;;
esac

reason="$(executable_text "${command}" | python3 -I "${here}/lib/git_calls.py" | python3 -I -c '
import json, os, re, subprocess, sys
cwd, root, branch = sys.argv[1], os.path.realpath(sys.argv[2]), sys.argv[3]
MAIN = "main"
COMMITTING = {"commit", "merge", "rebase", "reset", "cherry-pick", "revert", "am", "pull"}

def to_main(word):
    return word == MAIN or bool(re.fullmatch(r".*[:+/]" + MAIN, word))

for line in sys.stdin:
    c = json.loads(line)
    if c.get("unparsed"):
        print("could not be read, and it names a push to main" if re.search(r"push.*\bmain\b", sys.argv[4]) else "")
        break
    starts, cur = [cwd], cwd
    for d in c.get("cd", []):
        cur = os.path.join(cur, os.path.expanduser(d))
        starts.append(cur)
    wheres = []
    for start in starts:
        for d in c["C"]:
            start = os.path.join(start, os.path.expanduser(d))
        wheres.append(os.path.realpath(start))
    sub, args = c["sub"], c["args"]
    plain = sub in COMMITTING or sub in ("push", "branch", "update-ref", "symbolic-ref", "worktree", "switch", "checkout", "status", "log", "diff", "show", "add", "fetch", "config")
    alias = None if plain else next((x.split("=", 1)[1] for x in c["c"] if x.lower().startswith("alias." + sub.lower() + "=")), None)
    for w in ([] if plain or alias is not None else wheres):
        if os.path.isdir(w):
            alias = subprocess.run(["git", "-C", w, "config", "--get", "alias." + sub], capture_output=True, text=True).stdout.strip() or None
            if alias:
                break
    if alias:
        first = re.sub(r"^!\s*(?:\S*/)?git\s+", "", alias.strip()).lstrip("!").split()
        sub, args = (first[0], first[1:] + args) if first else (sub, args)
    flags = [a for a in args if a.startswith("-")]
    operands = [a for a in args if not a.startswith("-")]
    if sub == "push" and (any(f in ("--all", "--mirror") for f in flags) or any(to_main(o) for o in operands)):
        print("pushes to main"); break
    if sub == "branch" and MAIN in operands and any(re.fullmatch(r"-[A-Za-z]*[fdDmMcC][A-Za-z]*", f) for f in flags):
        print("moves, renames or deletes main"); break
    if sub in ("update-ref", "symbolic-ref") and any(o in (MAIN, "refs/heads/" + MAIN) for o in operands):
        print("rewrites main through ref plumbing"); break
    if sub == "worktree" and operands[:1] == ["add"] and (MAIN in operands[1:] or any(f in ("-b", "-B") for f in flags) and MAIN in operands):
        print("checks main out in another worktree"); break
    if sub in ("switch", "checkout") and (MAIN in operands or to_main(" ".join(operands))) and ("--ignore-other-worktrees" in flags or any(f in ("-C", "-B") for f in flags)):
        print("forces or resets main in another worktree"); break
    if sub not in COMMITTING and sub != "push":
        continue
    hit = None
    for where in wheres:
        git = lambda *a: subprocess.run(["git", "-C", where, *a], capture_output=True, text=True).stdout.strip()
        common = git("rev-parse", "--path-format=absolute", "--git-common-dir") if os.path.isdir(where) else ""
        if not common.endswith("/.git"):
            continue
        top = os.path.realpath(common[:-5])
        agent = os.path.join(top, ".agent")
        in_main_tree = (where == top or where.startswith(top + os.sep)) and not (where == agent or where.startswith(agent + os.sep))
        if in_main_tree and subprocess.run(["git", "-C", top, "branch", "--show-current"], capture_output=True, text=True).stdout.strip() == MAIN:
            hit = "would change main from its own worktree (git %s)" % sub
            break
    if hit:
        print(hit); break
' "${cwd}" "${root}" "${branch}" "${command}" 2>/dev/null)"

if [[ -n "${reason}" ]]; then
  deny "that command ${reason}. main is read-only: work in .agent/, and a template change goes on another branch, by a pull request the custodian merges on the person's yes."
fi
exit 0
