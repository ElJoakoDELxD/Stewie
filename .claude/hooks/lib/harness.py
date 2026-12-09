import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", ".."))
BASE = os.environ.get("STEWIE_DOCS_BASE", "https://code.claude.com/docs/en/")


def squash(text):
    return re.sub(r"\s+", " ", text).strip()


def vers(text):
    return tuple(int(x) for x in re.findall(r"\d+", text)[:3])


def rows():
    with open(os.path.join(ROOT, "knowledge", "harness.tsv"), encoding="utf-8") as f:
        for line in f:
            if line.strip() and not line.startswith("#"):
                yield (line.rstrip("\n").split("\t") + ["", "", "", ""])[:4]


def page(name):
    if BASE.startswith("file://"):
        with open(os.path.join(BASE[7:], name + ".md"), encoding="utf-8") as f:
            return squash(f.read())
    out = subprocess.run(["curl", "-fsSL", "--max-time", "8", BASE + name + ".md"], capture_output=True, timeout=10, check=True)
    return squash(out.stdout.decode("utf-8", "replace"))


def installed():
    try:
        out = subprocess.run(["claude", "--version"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return vers(out) or None


def main():
    table = list(rows())
    names = sorted({p for _, p, _, _ in table if p != "-"})
    pages = {}
    with ThreadPoolExecutor(len(names) or 1) as pool:
        for name, text in zip(names, pool.map(lambda n: _try(page, n), names)):
            pages[name] = text
    changed, unread = [], [n for n, t in pages.items() if t is None]
    for key, name, quote, guard in table:
        if key == "minimum" and "--docs-only" not in sys.argv:
            have = installed()
            if have is None:
                unread.append("the installed Claude Code version")
            elif have < vers(quote):
                changed.append(f"Claude Code {'.'.join(map(str, have))} is older than {quote}, which {guard} needs")
        elif key != "minimum" and name != "-" and pages.get(name) is not None and squash(quote) not in pages[name]:
            changed.append(f"{key}: the {name} page no longer says what {guard} rests on")
    for line in changed:
        print("CHANGED  " + line)
    if unread:
        print("UNVERIFIED  could not read: " + ", ".join(sorted(unread)))
    undocumented = [k for k, _, q, _ in table if q == "undocumented"]
    if changed or unread:
        print(f"Tell the person before other work. Still undocumented: {', '.join(undocumented)}.")
    return 1 if changed else 3 if unread else 0


def _try(fn, arg):
    try:
        return fn(arg)
    except Exception:
        return None


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"UNVERIFIED  the check itself failed ({type(e).__name__}). Tell the person before other work.")
        sys.exit(3)
