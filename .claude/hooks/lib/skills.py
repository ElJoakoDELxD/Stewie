import json
import os
import subprocess
import sys

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", ".."))
CATALOG = os.environ.get(
    "STEWIE_SKILLS_CATALOG",
    "https://raw.githubusercontent.com/anthropics/claude-plugins-official/main/.claude-plugin/marketplace.json",
)
MARKET = "claude-plugins-official"
SHOW = 8


def registry():
    seen = {}
    with open(os.path.join(ROOT, "knowledge", "skills.tsv"), encoding="utf-8") as f:
        for line in f:
            if line.strip() and not line.startswith("#"):
                name, source, verdict, note = (line.rstrip("\n").split("\t") + ["", "", "", ""])[:4]
                seen[(name, source)] = (verdict, note)
    return seen


def catalog():
    if CATALOG.startswith("file://"):
        with open(CATALOG[7:], encoding="utf-8") as f:
            return json.load(f)
    out = subprocess.run(["curl", "-fsSL", "--max-time", "8", CATALOG], capture_output=True, timeout=10, check=True)
    return json.loads(out.stdout.decode("utf-8"))


def origin(entry):
    src = entry.get("source")
    if isinstance(src, str):
        return "in the catalog's own repository"
    url = (src or {}).get("url") or (src or {}).get("repo") or (src or {}).get("source") or "?"
    url = url.removeprefix("https://").removeprefix("github.com/").removesuffix(".git")
    pin = "pinned" if (src or {}).get("sha") else "not pinned"
    return f"external, {url}, {pin}"


def main():
    full = "--all" in sys.argv
    try:
        plugins = catalog()["plugins"]
    except Exception:
        print(f"Skill discovery: UNVERIFIED, could not read the {MARKET} catalog. Say so if the person asks for a new skill.")
        return 3
    seen = registry()
    new = [p for p in plugins if (p.get("name"), MARKET) not in seen]
    new.sort(key=lambda p: (not isinstance(p.get("source"), str), p.get("name", "")))
    open_ = sorted(n for (n, s), (v, _) in seen.items() if v == "candidate")
    if not new:
        line = f"Skill discovery: {len(plugins)} entries in {MARKET}, none new since knowledge/skills.tsv."
    else:
        shown = new if full else new[:SHOW]
        names = "; ".join(f"{p.get('name')} ({origin(p)}): {p.get('description', '')[:100]}" for p in shown)
        more = "" if len(shown) == len(new) else f"; and {len(new) - len(shown)} more (tools/bin/skills --all)"
        line = f"Skill discovery: {len(new)} new in {MARKET}: {names}{more}."
    print(line)
    if open_:
        print("Candidates the person has not decided: " + ", ".join(open_) + ".")
    if new or open_:
        print("Name one only when it fits the work at hand. The official name is not a review: nothing installs before malicious-code-review and the person's approved pull request; record each verdict in knowledge/skills.tsv.")
    return 1 if new else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"Skill discovery: UNVERIFIED, the check itself failed ({type(e).__name__}).")
        sys.exit(3)
