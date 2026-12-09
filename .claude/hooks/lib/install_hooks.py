import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
from pathlib import Path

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
    command = REF.sub(shlex.quote(str(dest / "hooks")) + "/", hook["command"])
    return dict(hook, command="CLAUDE_PROJECT_DIR=" + shlex.quote(str(repo)) + " " + command)


def canary(repo, dest, commit):
    line = "Stewie's guards are active: installed from " + commit + " into " + str(dest) + ", for " + str(repo) + "."
    return {"type": "command", "command": "printf '%s\\n' " + shlex.quote(line), "timeout": 5}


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
    if dest.exists():
        unlock(dest)
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    shutil.copytree(source_repo / ".claude" / "hooks", dest / "hooks")
    hooks = {event: [dict(g, hooks=[rewrite(h, repo, dest) for h in g["hooks"]]) for g in groups] for event, groups in source.get("hooks", {}).items()}
    hooks.setdefault("SessionStart", []).insert(0, {"hooks": [canary(repo, dest, commit)]})
    target = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "settings.json"
    current = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {}
    current["hooks"] = hooks
    current["env"] = dict(current.get("env") or {}, **(source.get("env") or {}), STEWIE_GUARDS=str(dest))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(current, indent=2) + "\n", encoding="utf-8")
    lock(dest)
    print("install-hooks: " + str(sum(len(g["hooks"]) for gs in hooks.values() for g in gs)) + " hooks from " + commit + " in " + str(target) + "; scripts in " + str(dest) + ", read-only")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
