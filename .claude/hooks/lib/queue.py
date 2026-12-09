import json
import os
import re
import sys
from pathlib import Path

FRONT = re.compile(r"\A---[ \t]*\n(.*?)^---[ \t]*$", re.S | re.M)
PERSON = re.compile(r"<message ([^>]*)>")
ATTR = re.compile(r'(?:^|\s)([\w-]+)="([^"]*)"')
NOT_TYPED = ("<coordinator-relay", "<task-notification", "[Subagent hand-back]", "<command-name>", "<local-command-")


def typed(prompt):
    text = prompt.lstrip()
    if not text or text.startswith("/") or any(mark in text for mark in NOT_TYPED):
        return False
    if text.startswith("<wake "):
        found = PERSON.findall(text)
        if len(found) != 1:
            return False
        attrs = dict(ATTR.findall(found[0]))
        return attrs.get("from") == "human" and attrs.get("trust") == "principal"
    return not text.startswith("<")


def fields(path):
    try:
        m = FRONT.match(path.read_text(encoding="utf-8").lstrip("﻿").replace("\r\n", "\n"))
    except (OSError, UnicodeDecodeError):
        return {}
    out = {}
    for line in (m.group(1).split("\n") if m else []):
        key, sep, value = line.partition(":")
        if sep and not key.startswith((" ", "\t")):
            out.setdefault(key.strip(), value.strip())
    return out


def queue(root):
    folder = root / ".agent" / "memory" / "open"
    if not folder.is_dir():
        return None
    items = []
    for path in sorted(folder.glob("*.md")):
        if path.name.startswith("_"):
            continue
        f = fields(path)
        if f.get("status") != "open":
            continue
        rank = f.get("rank", "")
        items.append((int(rank) if rank.isdigit() else 10**9, f.get("opened", ""), path.name, f.get("title") or path.stem))
    return sorted(items)


def main():
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    if not isinstance(data, dict) or not typed(str(data.get("prompt") or "")):
        return 0
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ".")
    lines = ["Stewie queue: open your reply with the person's request, improved: one line in their language, clearer and complete, same intent. Then place it in the queue: the current item, or a new open item with its rank. Finish the current item first unless the person moves it; when the request is a detour, say so once and do not refuse it."]
    items = queue(root)
    if items is None:
        lines.append("No agent memory here: keep the queue where this chat keeps its memory, one ranked list.")
    elif not items:
        lines.append("The queue is empty (.agent/memory/open/).")
    else:
        rank, _, name, title = items[0]
        lines.append("Current item: %s (.agent/memory/open/%s). Open items: %d." % (title, name, len(items)))
    print(" ".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
