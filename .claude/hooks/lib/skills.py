import json
import os
import re
import subprocess
import sys

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", ".."))
CATALOG = "https://raw.githubusercontent.com/anthropics/claude-plugins-official/main/.claude-plugin/marketplace.json"
if os.environ.get("STEWIE_SKILLS_CATALOG", "").startswith("file://"):
    CATALOG = os.environ["STEWIE_SKILLS_CATALOG"]
MARKET = "claude-plugins-official"
SHOW = 8


def registry():
    seen = {}
    with open(os.path.join(ROOT, "knowledge", "skills.tsv"), encoding="utf-8") as f:
        for line in f:
            if line.strip() and not line.startswith("#"):
                name, source, verdict, _, pin = (line.rstrip("\n").split("\t") + [""] * 5)[:5]
                seen[(name, source)] = (verdict, pin)
    return seen


def catalog():
    if CATALOG.startswith("file://"):
        with open(CATALOG[7:], encoding="utf-8") as f:
            return json.load(f)
    out = subprocess.run(["curl", "-fsSL", "--proto", "=https", "--proto-redir", "=https", "--max-time", "8", "--", CATALOG], capture_output=True, timeout=10, check=True)
    return json.loads(out.stdout.decode("utf-8"))


def clean(text, cap=60):
    return re.sub(r"[^A-Za-z0-9._@/-]", "", str(text))[:cap] or "?"


def pin(entry):
    src = entry.get("source")
    if isinstance(src, str):
        return "in-repo:" + clean(src)
    src = src if isinstance(src, dict) else {}
    url = str(src.get("url") or src.get("repo") or "?").removeprefix("https://").removeprefix("github.com/").removesuffix(".git")
    return clean(url, 100) + ("/" + clean(src["path"], 100) if src.get("path") else "") + "@" + clean(src.get("sha") or src.get("ref") or "unpinned", 40)


def label(entry):
    where = pin(entry)
    kind = "catalog repo" if where.startswith("in-repo:") else "external " + where
    return f"{clean(entry.get('name'))} ({clean(entry.get('category') or '?', 20)}, {kind})"


def main():
    full = "--all" in sys.argv
    try:
        plugins = [p for p in catalog()["plugins"] if isinstance(p, dict)]
    except Exception:
        print(f"Skill discovery: UNVERIFIED, could not read the {MARKET} catalog. Say so if the person asks for a new skill.")
        return 3
    seen = registry()
    new = [p for p in plugins if (clean(p.get("name")), MARKET) not in seen]
    moved = [p for p in plugins if seen.get((clean(p.get("name")), MARKET), ("", pin(p)))[1] != pin(p)]
    new.sort(key=lambda p: (not isinstance(p.get("source"), str), clean(p.get("name"))))
    undecided = sorted(n for (n, _), (v, _) in seen.items() if v == "candidate")
    if not new:
        print(f"Skill discovery: {len(plugins)} entries in {MARKET}, none new since knowledge/skills.tsv.")
    else:
        shown = new if full else new[:SHOW]
        more = "" if len(shown) == len(new) else f"; and {len(new) - len(shown)} more (tools/bin/skills --all)"
        print(f"Skill discovery: {len(new)} new in {MARKET}: {'; '.join(map(label, shown))}{more}.")
    if moved:
        print("Source changed since knowledge/skills.tsv, review again before any use: " + "; ".join(map(label, moved)) + ".")
    if undecided:
        print("Candidates the person has not decided: " + ", ".join(undecided) + ".")
    if new or moved or undecided:
        print("Name one only when it fits the work at hand. The official name is not a review: nothing installs before malicious-code-review and the person's approved pull request; record each verdict in knowledge/skills.tsv.")
    return 1 if new or moved else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"Skill discovery: UNVERIFIED, the check itself failed ({type(e).__name__}).")
        sys.exit(3)
