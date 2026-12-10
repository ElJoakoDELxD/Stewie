#!/usr/bin/env python3
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRAGMENTS = os.path.join(ROOT, "changelog.d")
HEADER = re.compile(r"\A---\nstart: ([+-]?\d+)\nwords: ([+-]?\d+)\n---\n(.+)\Z", re.S)


def load():
    found = []
    if os.path.isdir(FRAGMENTS):
        for name in sorted(os.listdir(FRAGMENTS)):
            if not name.endswith(".md"):
                continue
            with open(os.path.join(FRAGMENTS, name), encoding="utf-8") as f:
                m = HEADER.match(f.read())
            if not m or not m.group(3).strip():
                sys.exit("changelog.d/%s: need '---', 'start: <+-n>', 'words: <+-n>', '---', then the note" % name)
            found.append((name, int(m.group(1)), int(m.group(2)), m.group(3).strip()))
    return found


def totals():
    frags = load()
    return sum(f[1] for f in frags), sum(f[2] for f in frags)


def release(version):
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        sys.exit("version must be X.Y.Z")
    frags = load()
    if not frags:
        sys.exit("no fragments in changelog.d/")
    start, words = totals()
    log_path = os.path.join(ROOT, "CHANGELOG.md")
    with open(log_path, encoding="utf-8") as f:
        log = f.read()
    notes = "\n\n".join(f[3] for f in frags)
    if re.search(r"^## Unreleased$", log, re.M):
        log = re.sub(r"^## Unreleased\n\n?", lambda m: "## %s\n\n%s\n\n" % (version, notes), log, count=1, flags=re.M)
    else:
        log = re.sub(r"^## ", lambda m: "## %s\n\n%s\n\n## " % (version, notes), log, count=1, flags=re.M)
    sizes_path = os.path.join(ROOT, "tests", "sizes.sh")
    with open(sizes_path, encoding="utf-8") as f:
        sizes = f.read()
    for key, delta in (("BASE_START", start), ("BASE_WORDS", words)):
        sizes, n = re.subn(r"^%s=(\d+)$" % key, lambda m, d=delta: "%s=%d" % (key, int(m.group(1)) + d), sizes, flags=re.M)
        if n != 1:
            sys.exit("tests/sizes.sh has no single %s line" % key)
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(log)
    with open(sizes_path, "w", encoding="utf-8") as f:
        f.write(sizes)
    for name, *_ in frags:
        os.remove(os.path.join(FRAGMENTS, name))


def main(argv):
    if argv[1:2] == ["totals"] and len(argv) == 2:
        print("%d %d" % totals())
    elif argv[1:2] == ["release"] and len(argv) == 3:
        release(argv[2])
    else:
        sys.exit("usage: fragments.py totals | release X.Y.Z (format: changelog.d/README)")


if __name__ == "__main__":
    main(sys.argv)
