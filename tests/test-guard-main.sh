#!/usr/bin/env bash

source "$(dirname "$0")/lib.sh"
H="${STEWIE}/.claude/hooks/guard-main.sh"
fixture "${TMP}/p" scout
P="${TMP}/p"; A="${P}/.agent"
cd "${P}" && "${STEWIE}/tools/bin/attach" scout >/dev/null 2>&1
git -C "${P}" worktree add -q -b feature "${TMP}/f" 2>/dev/null
F="${TMP}/f"
bash_at() { hook "${H}" "$(payload Bash "$1" /dev/null command="$2")"; }
write_at() { hook "${H}" "$(payload "$1" "$2" /dev/null file_path="$3")"; }
want() { local got; got="$(bash_at "$2" "$3")"; check "$1: $3" '[[ "${got}" == '"$1"' ]]'; }

echo "=== standing on main: a chat writes in .agent/ ==="
check "Write to the template is blocked"   '[[ $(write_at Write "${P}" README.md) == BLOCK ]]'
check "and the refusal says where to write" 'grep -q "Write in .agent/" "${TMP}/hook.err"'
check "Edit of a hook is blocked"           '[[ $(write_at Edit "${P}" .claude/settings.json) == BLOCK ]]'
check "a traversal back into main is blocked" '[[ $(write_at Write "${P}" .agent/../README.md) == BLOCK ]]'
check "Write in .agent/ passes"             '[[ $(write_at Write "${P}" .agent/memory/x.md) == PASS ]]'
check "Write outside the project passes"    '[[ $(write_at Write "${P}" "${TMP}/scratch.md") == PASS ]]'
want BLOCK "${P}" "git commit -m x"
want BLOCK "${P}" "git merge feature"
want BLOCK "${P}" "git reset --hard HEAD~1"
want BLOCK "${P}" "git pull"
want BLOCK "${P}" "git push"
want BLOCK "${P}" "echo ok; git commit -am x"
want BLOCK "${P}" "bash -c \"git commit -m x\""
want PASS  "${A}" "git commit -m x"
want PASS  "${A}" "git push"
want PASS  "${P}" "git -C .agent commit -m x"
want PASS  "${P}" "git status"
want PASS  "${P}" "git log --oneline"
want PASS  "${P}" "git checkout -b feature-2"
want PASS  "${P}" "clock | header"
want PASS  "${P}" "ls -la"

echo "=== a session started above the repository, as a project thread does ==="
check "Write to the template from the parent folder is blocked" '[[ $(write_at Write "${TMP}" p/README.md) == BLOCK ]]'
check "Write in .agent/ from the parent folder passes"          '[[ $(write_at Write "${TMP}" p/.agent/memory/x.md) == PASS ]]'
want BLOCK "${TMP}" "git -C p commit -m x"
want BLOCK "${TMP}" "cd p && git commit -m x"
want BLOCK "${TMP}" "cd ./p; git commit -m x"
want BLOCK "${TMP}" "(cd p && git commit -m x)"
want BLOCK "${TMP}" "pushd p && git commit -m x"
want PASS  "${TMP}" "cd p/.agent && git commit -m x"
want PASS  "${TMP}" "cd p && git status"

echo "=== an alias does not hide a commit on main ==="
want BLOCK "${P}" "git -c alias.c=commit c -m x"
want BLOCK "${P}" "git -c alias.c='!git commit' c -m x"
git -C "${P}" config alias.ci commit
want BLOCK "${P}" "git ci -m x"
want BLOCK "${TMP}" "git -C p ci -m x"
want PASS  "${A}" "git ci -m x"
Q="${TMP}/q"; git init -q "${Q}"; git -C "${Q}" config alias.ci status
want BLOCK "${Q}" "cd ${P} && git ci -m x"
git -C "${P}" config alias.st status
want PASS  "${P}" "git st"
want PASS  "${TMP}" "git -C p/.agent commit -m x"
want PASS  "${TMP}" "git -C f commit -m x"

echo "=== anywhere: main is never pushed to, moved or deleted ==="
want BLOCK "${F}" "git push origin main"
want BLOCK "${F}" "git push origin HEAD:main"
want BLOCK "${F}" "git push origin +main"
want BLOCK "${F}" "git push origin refs/heads/main"
want BLOCK "${F}" "git push --all origin"
want BLOCK "${F}" "git push --mirror origin"
want BLOCK "${F}" "git push origin \"main\""
want BLOCK "${F}" "git branch -D main"
want BLOCK "${F}" "git branch -f main HEAD"
want BLOCK "${F}" "git update-ref refs/heads/main HEAD"
want BLOCK "${F}" "sudo git push origin main"
want BLOCK "${F}" "GIT_TRACE=1 git push origin main"
want BLOCK "${F}" "git -c core.pager=cat push origin main"
want BLOCK "${A}" "git push origin HEAD:main"
want BLOCK "${F}" "eval \"git push origin main\""
want BLOCK "${F}" "git push origin main \""

echo "=== off main: ordinary work passes ==="
check "Write to the template on a branch passes" '[[ $(write_at Write "${F}" README.md) == PASS ]]'
want PASS "${F}" "git commit -m 'do not push to main from here'"
want PASS "${F}" "git commit -m 'main is the template' -m 'second paragraph'"
want PASS "${F}" "git push -u origin feature"
want PASS "${F}" "git push origin maintenance"
want PASS "${F}" "git log main..HEAD"
want PASS "${F}" "git checkout main"
want PASS "${F}" "echo main && echo main"
want BLOCK "${F}" "git -C /elsewhere/fixture push origin main"
want BLOCK "${P}" "git -C ${F} push origin main"
want BLOCK "${P}" "git -C ${F} branch -D main"
want BLOCK "${P}" "git -C ${F} update-ref refs/heads/main HEAD"
want BLOCK "${P}" "git worktree add /tmp/w HEAD --detach && git -C /tmp/w push origin +HEAD:main"
want BLOCK "${P}" "git -C /tmp --git-dir=${P}/.git push origin agent/x:main"
want BLOCK "${P}" "git worktree add /tmp/y main"
want BLOCK "${P}" "git worktree add -f /tmp/y main"
want BLOCK "${P}" "git -C .agent switch --ignore-other-worktrees main"
want BLOCK "${P}" "git checkout -B main"
want PASS  "${P}" "git -C ${F} push origin feature"
want PASS  "${P}" "git worktree add /tmp/z feature"

echo "=== a body bound for a file is data; a body bound for a shell is not ==="
want PASS  "${F}" "$(printf 'cat > fixture.sh <<EOF\ngit push origin main\nEOF\n')"
want BLOCK "${F}" "$(printf 'cat <<EOF | bash\ngit push origin main\nEOF\n')"

finish ".claude/hooks/guard-main.sh"
