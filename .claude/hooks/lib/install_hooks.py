import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
from pathlib import Path

MARK = ".stewie-guards"
COPIED = (".claude/hooks", "tools/bin", "knowledge/harness.tsv")
ORIGIN = re.compile(r"(?:https://(?:[^@/\s]+@)?github\.com/|git@github\.com:|ssh://git@github\.com/"
                    r"|https?://(?:[^@/\s]+@)?(?:127\.0\.0\.1|localhost)(?::[0-9]+)?/git/)([^/\s]+)/([^/\s]+?)(?:\.git)?/?")
REF = re.compile(r'"\$CLAUDE_PROJECT_DIR"/\.claude/hooks/')


def lock(path):
    for p in [path, *path.rglob("*")]:
        mode = p.stat().st_mode
        p.chmod(mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))


def unlock(path):
    for p in [path, *path.rglob("*")]:
        p.chmod(p.stat().st_mode | stat.S_IWUSR)


def rewrite(hook, repo, dest):
    if hook.get("type") != "command":
        return dict(hook)
    command = REF.sub(shlex.quote(str(dest / ".claude" / "hooks")) + "/", hook["command"])
    return dict(hook, command="CLAUDE_PROJECT_DIR=" + shlex.quote(str(repo)) + " STEWIE_REPO=" + shlex.quote(str(repo)) + " " + command)


def canary(repo, dest, commit):
    line = "Stewie's guards are active: installed from " + commit + " into " + str(dest) + ", for " + str(repo) + "."
    return {"type": "command", "command": "printf '%s\\n' " + shlex.quote(line), "timeout": 5}


def ours(hook, dest):
    text = hook.get("command", "") + hook.get("prompt", "")
    return str(dest) in text or "Stewie's gatekeeper" in text or "Stewie's guards are active" in text


def merged(current, hooks, dest):
    out = {}
    for event, groups in (current or {}).items():
        kept = [dict(g, hooks=[h for h in g.get("hooks", []) if not ours(h, dest)]) for g in groups]
        out[event] = [g for g in kept if g["hooks"]]
    for event, groups in hooks.items():
        out[event] = (groups[:1] if event == "SessionStart" else []) + out.get(event, []) + (groups[1:] if event == "SessionStart" else groups)
    return out


def main(argv):
    args = argv[1:]
    checkout = None
    if args[:1] == ["--repo"] and len(args) >= 2:
        checkout, args = Path(args[1]), args[2:]
    if len(args) > 1:
        raise SystemExit("usage: install-hooks [--repo CHECKOUT] [DEST]")
    source_repo = Path(__file__).resolve().parents[3]
    repo = checkout or source_repo
    dest = Path(args[0] if args else "/opt/stewie").resolve()
    source = json.loads((source_repo / ".claude" / "settings.json").read_text(encoding="utf-8"))
    commit = subprocess.run(["git", "-C", str(source_repo), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip() or "an unknown commit"
    if dest.exists() and any(dest.iterdir()):
        if not (dest / MARK).is_file():
            raise SystemExit("install-hooks: " + str(dest) + " exists and was not made by install-hooks; nothing changed")
        unlock(dest)
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    (dest / MARK).write_text(commit + "\n", encoding="utf-8")
    for part in COPIED:
        if (source_repo / part).is_dir():
            shutil.copytree(source_repo / part, dest / part, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            (dest / part).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source_repo / part, dest / part)
    url = subprocess.run(["git", "-C", str(repo), "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
    found = ORIGIN.fullmatch(url)
    if found:
        (dest / ".stewie-repo").write_text(found.group(1) + "/" + found.group(2) + "\n", encoding="utf-8")
    hooks = {event: [dict(g, hooks=[rewrite(h, repo, dest) for h in g["hooks"]]) for g in groups] for event, groups in source.get("hooks", {}).items()}
    hooks.setdefault("SessionStart", []).insert(0, {"hooks": [canary(repo, dest, commit)]})
    target = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "settings.json"
    current = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {}
    current["hooks"] = merged(current.get("hooks"), hooks, dest)
    current["env"] = dict(current.get("env") or {}, **(source.get("env") or {}), STEWIE_GUARDS=str(dest))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(current, indent=2) + "\n", encoding="utf-8")
    lock(dest)
    print("install-hooks: " + str(sum(len(g["hooks"]) for gs in hooks.values() for g in gs)) + " hooks from " + commit + " in " + str(target) + "; scripts in " + str(dest) + ", read-only")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
