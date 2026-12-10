import fnmatch
import hashlib
import json
import os
import re
import sqlite3
import stat
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

ROOT = Path(os.environ.get("STEWIE_REPO") or Path(__file__).resolve().parents[3]).resolve()
STORE = ROOT / ".memory"
ARCH = re.compile(r"^(CLAUDE\.md|README\.md|CONTRIBUTING\.md|rules/.+\.md|knowledge/.+\.md|memory/_example/.+\.md"
                  r"|\.claude/(skills|agents)/.+\.md|\.claude/hooks/.+|\.claude/settings\.json|tools/bin/[^/]+"
                  r"|tests/[^/]+\.sh|\.github/workflows/.+\.ya?ml)$")
CODE = re.compile(r"\.(sh|py|ya?ml)$|^tools/bin/")
HEAD = re.compile(r"^(#{1,4})\s+(.+?)\s*#*\s*$")
ITEM = re.compile(r"^(?:[-*]|\d+\.)\s+(.*)$")
ROW = re.compile(r"^\|(.+)\|\s*$")
SEP = re.compile(r"^\|[\s:|-]+\|\s*$")
PATHISH = re.compile(r"(?<![\w$/{])((?:\.{0,2}[\w-]+/)*[\w.-]+\.(?:md|sh|py|json|ya?ml)|(?:tools/bin|\.claude/hooks|\.claude/skills|\.claude/agents|rules|knowledge|tests)/[\w.-]+)")
TICK = re.compile(r"`([\w][\w-]*)`")
SKILLWORD = re.compile(r"\b([\w-]+) skill\b")
COMMITS = re.compile(r"\(((?:[0-9a-f]{7,40}(?:,\s*)?)+)\)")
CODELINE = re.compile(r"BLOCKED|echo |printf |reason|usage|^\s*def |^\s*[\w-]+\(\)\s*\{")
OPENER = re.compile(r"(?<!<)<<(?!<)-?\s*([\x27\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
QUOTED = re.compile(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"")
FENCE = re.compile(r"^\s{0,3}(```|~~~)")
FRONT = re.compile(r"\A---[ \t]*\n(.*?)^---[ \t]*(?:\n|\Z)", re.S | re.M)
MACHINE = ("<command-", "<local-command-")
BOM = chr(0xFEFF)


def git(*args):
    try:
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def frontmatter(text):
    text = text.lstrip(BOM).replace("\r\n", "\n")
    m = FRONT.match(text)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).split("\n"):
        key, sep, value = line.partition(":")
        if sep and key.strip() and not key.startswith((" ", "\t")):
            meta.setdefault(key.strip(), []).append(value.strip())
    return meta, text[m.end():].lstrip("\n")


def unfenced(lines):
    fence = False
    for line in lines:
        if FENCE.match(line):
            fence = not fence
        elif not fence:
            yield line


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48] or "section"


def plain(text):
    return re.sub(r"\]\([^)]*\)|[*`\[\]]", "", text).strip()


def label(text):
    bold = re.match(r"\*\*(.+?)\*\*", text)
    words = plain(bold.group(1) if bold else text).split()
    return " ".join(words[:14]) + ("…" if len(words) > 14 and not bold else "")


class Graph:
    def __init__(self, paths, tools, skills):
        self.nodes, self.edges = {}, set()
        self.paths, self.tools, self.skills = paths, tools, skills
        self.bases = {}
        for p in paths:
            self.bases.setdefault(p.rsplit("/", 1)[-1], []).append(p)

    def node(self, nid, kind, path, line, title, body, parent=None, meta=None):
        base, n = nid, 2
        while nid in self.nodes:
            nid, n = f"{base}-{n}", n + 1
        self.nodes[nid] = dict(id=nid, kind=kind, path=path, line=line, title=title, body=body.strip(), meta=meta or {})
        if parent:
            self.edges.add((nid, parent, "part-of"))
        return nid

    def resolve(self, ref):
        ref = ref.strip().rstrip("/")
        if ref.startswith("./"):
            ref = ref[2:]
        if ref in self.nodes or ref in self.paths:
            return ref
        if ref.startswith(".claude/skills/") and ref.count("/") == 2:
            return ref + "/SKILL.md" if ref + "/SKILL.md" in self.paths else None
        if ref.startswith("tools/bin/") and ref in self.paths:
            return ref
        hits = [p for p in self.paths if p.endswith("/" + ref)] or self.bases.get(ref, [])
        return hits[0] if len(hits) == 1 else None

    def refs(self, text):
        out = set()
        text = re.sub(r"\$\{?\w+\}?\"?/", " ", text)
        for m in PATHISH.finditer(text):
            r = self.resolve(m.group(1))
            if r:
                out.add(r)
        for name in TICK.findall(text):
            if name in self.tools:
                out.add("tools/bin/" + name)
        for name in SKILLWORD.findall(text):
            if name in self.skills:
                out.add(f".claude/skills/{name}/SKILL.md")
        return out

    def markdown(self, path, text, kind):
        text = text.lstrip(BOM).replace("\r\n", "\n")
        meta, body = frontmatter(text)
        offset = text[:len(text) - len(body)].count("\n")
        lines = body.split("\n")
        first = next((heading(line) for line in unfenced(lines) if heading(line)), None)
        title = meta.get("title", [None])[0] or (first.group(2) if first and len(first.group(1)) == 1 else path)
        fid = self.node(path, meta.get("kind", [kind])[0], path, 1, title, "", None, meta)
        stack, cur, intro, item, rows = [(0, fid)], fid, [], None, 0

        def close_item():
            nonlocal item
            if item:
                nid, ln, buf = item
                self.node(nid, "item", path, ln, label(buf[0]), "\n".join(buf), cur)
                item = None

        def close_section():
            close_item()
            self.nodes[cur]["body"] = (self.nodes[cur]["body"] + "\n" + "\n".join(intro)).strip()
            intro.clear()

        count, fence = 0, False
        for i, line in enumerate(lines, offset + 1):
            if fence or FENCE.match(line):
                fence = fence != bool(FENCE.match(line))
                if item:
                    item[2].append(line.strip())
                else:
                    intro.append(line)
                continue
            h = heading(line)
            if h:
                if len(h.group(1)) == 1 and cur == fid and not intro and count == 0:
                    count += 1
                    continue
                close_section()
                level = len(h.group(1))
                while stack and stack[-1][0] >= level:
                    stack.pop()
                parent = stack[-1][1] if stack else fid
                cur = self.node(f"{path}#{slug(h.group(2))}", "section", path, i, plain(h.group(2)), "", parent)
                stack.append((level, cur))
                rows = 0
                continue
            it = ITEM.match(line)
            row = ROW.match(line)
            if it:
                close_item()
                count += 1
                item = (f"{cur}/{count}", i, [it.group(1)])
            elif row and not SEP.match(line):
                close_item()
                rows += 1
                if rows > 1:
                    count += 1
                    cells = [c.strip() for c in row.group(1).split("|")]
                    self.node(f"{cur}/{count}", "item", path, i, label(cells[0]), " | ".join(cells), cur)
            elif item and line.strip() and (line[:1] in " \t" or item[2][-1].strip()):
                item[2].append(line.strip())
            else:
                close_item()
                if line.strip() and not SEP.match(line):
                    intro.append(line)
                if not row:
                    rows = 0
        close_section()
        for link in meta.get("links", []):
            for part in re.split(r",\s*", link.strip("[] ")):
                typ, sep, target = part.partition(":")
                if sep and target:
                    self.edges.add((fid, target.strip(), typ.strip()))
        for about in meta.get("about", []):
            m = re.match(r"(\S+)", about)
            if m and self.resolve(m.group(1)):
                self.edges.add((fid, self.resolve(m.group(1)), "about"))

    def code(self, path, text):
        body = "\n".join(line.strip() for line in text.split("\n") if CODELINE.search(line))[:4000]
        fid = self.node(path, "code", path, 1, path, body)
        for r in self.refs(text):
            if r != path:
                self.edges.add((fid, r, "tests" if path.startswith("tests/") else "uses"))

    def settings(self, path, text):
        fid = self.node(path, "config", path, 1, path, "")
        try:
            hooks = json.loads(text).get("hooks", {})
        except ValueError:
            return
        for event, groups in hooks.items():
            for gi, group in enumerate(groups):
                for hi, h in enumerate(group.get("hooks", [])):
                    what = "agent judge, " + h.get("model", "") if h.get("type") == "agent" else h.get("command", "")
                    cond = f" if {h['if']}" if h.get("if") else ""
                    title = f"{event} {group.get('matcher') or '*'}{cond}: {what}"[:160]
                    nid = self.node(f"{path}#{slug(event)}-{gi + 1}-{hi + 1}", "wiring", path, 1, title, h.get("prompt", "")[:300], fid)
                    own = h.get("prompt", "").partition("\n<criterion>\n")[0]
                    for r in self.refs(h.get("command", "") + " " + own):
                        self.edges.add((nid, r, "wires"))

    def link(self):
        for nid, n in list(self.nodes.items()):
            if n["kind"] in ("code", "wiring", "config"):
                continue
            text = n["title"] + "\n" + n["body"]
            for r in self.refs(text):
                if r != n["path"]:
                    self.edges.add((nid, r, "mentions"))
            commits = [c for group in COMMITS.findall(text) for c in re.split(r",\s*", group)]
            commits += [v.split()[0] for v in n["meta"].get("verified", []) if v.split()]
            if commits:
                n["meta"]["commits"] = commits


def tracked():
    out = git("ls-files", "-co", "--exclude-standard").split("\n")
    return sorted(p for p in out if p and (ROOT / p).is_file() and not (ROOT / p).is_symlink())


def md_files(d):
    out = []
    for base, subdirs, names in os.walk(d, followlinks=False):
        subdirs.sort()
        out += [Path(base) / n for n in sorted(names) if n.endswith(".md") and not (Path(base) / n).is_symlink()]
    return out


def notes_dirs(extra):
    dirs = []
    for d in extra:
        if os.path.realpath(d) != os.path.abspath(d) or not inside(d):
            raise SystemExit(f"memory: {d} is outside the copy or reached through a link")
        dirs.append(Path(d))
    agent = ROOT / ".agent" / "memory"
    if agent.is_dir() and os.path.realpath(agent) == os.path.abspath(agent) and inside(agent):
        dirs.append(agent)
    return dirs


def build(extra=()):
    files = [p for p in tracked() if ARCH.match(p)]
    tools = {p.split("/")[-1] for p in files if p.startswith("tools/bin/")}
    skills = {p.split("/")[2] for p in files if p.startswith(".claude/skills/")}
    notes = []
    for d in notes_dirs(extra):
        for f in md_files(d):
            try:
                rel = str(f.resolve().relative_to(ROOT.resolve()))
            except ValueError:
                rel = str(f)
            notes.append((rel, f))
    g = Graph(set(files) | {r for r, _ in notes}, tools, skills)
    for p in files:
        text = (ROOT / p).read_text(errors="replace")
        if p == ".claude/settings.json":
            g.settings(p, text)
        elif p.endswith(".md"):
            kind = "rule" if p.startswith("rules/") else "knowledge" if p.startswith("knowledge/") else "doc"
            g.markdown(p, text, kind)
        else:
            g.code(p, text)
    for rel, f in notes:
        text = safe_read(f)
        if text is not None:
            g.markdown(rel, text, "note")
    g.link()
    return g


def signature(extra=()):
    rows = [p for p in tracked() if ARCH.match(p)]
    rows += [str(f) for d in notes_dirs(extra) for f in md_files(d)]
    out = []
    for p in rows:
        try:
            s = (ROOT / p).stat()
        except OSError:
            continue
        out.append(f"{p} {s.st_mtime_ns} {s.st_size}")
    return hashlib.sha256("\n".join(out).encode()).hexdigest()


def ready(extra=()):
    sig = signature(extra)
    path = STORE / "graph.db"
    if path.is_file():
        try:
            db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
            try:
                row = db.execute("select value from info where key = 'signature'").fetchone()
            finally:
                db.close()
            if row and row[0] == sig:
                return
        except sqlite3.Error:
            pass
    index(extra, sig)


def connect():
    return sqlite3.connect((STORE / "graph.db").as_uri() + "?mode=ro", uri=True)


def index(extra=(), sig=None):
    sig = sig or signature(extra)
    if STORE.is_symlink():
        raise SystemExit("memory: .memory is a symlink; it writes nothing outside the copy")
    g = build(extra)
    tmp = STORE / "graph.db.new"
    STORE.mkdir(exist_ok=True)
    if tmp.exists():
        tmp.unlink()
    db = sqlite3.connect(tmp)
    db.executescript("""
        create table node(id text primary key, kind text, path text, line int, title text, body text, meta text);
        create table edge(src text, dst text, type text);
        create index edge_src on edge(src);
        create index edge_dst on edge(dst);
        create virtual table fts using fts5(id unindexed, title, body, tokenize='porter unicode61 remove_diacritics 2');
        create table info(key text primary key, value text);
    """)
    db.execute("insert into info values('signature', ?)", (sig,))
    for n in g.nodes.values():
        db.execute("insert into node values(?,?,?,?,?,?,?)",
                   (n["id"], n["kind"], n["path"], n["line"], n["title"], n["body"], json.dumps(n["meta"])))
        if n["kind"] not in ("config",):
            db.execute("insert into fts values(?,?,?)", (n["id"], n["title"], n["body"]))
    db.executemany("insert into edge values(?,?,?)", sorted(g.edges))
    db.commit()
    db.close()
    os.replace(tmp, STORE / "graph.db")
    return len(g.nodes), len(g.edges)


def query(q, limit=5, kinds=None):
    terms = [t for t in re.findall(r"\w+", q.lower()) if len(t) > 1]
    if not terms:
        return []
    db = connect()
    match = " OR ".join('"%s" OR "%s"*' % (t, t) for t in terms)
    rows = db.execute("select fts.id, snippet(fts, 2, '[', ']', '…', 12), bm25(fts, 0.0, 2.0, 1.0) r, node.kind, node.title, node.path, node.line "
                      "from fts join node on node.id = fts.id where fts match ? order by r limit ?", (match, limit * 6)).fetchall()
    out = []
    for nid, snip, _, kind, title, path, line in rows:
        if kinds and kind not in kinds:
            continue
        out.append(dict(id=nid, kind=kind, title=title, path=path, line=line, snippet=snip.replace("\n", " ")))
        if len(out) >= limit:
            break
    return out


def neighbours(db, nid, limit=6):
    rows = db.execute("select '→', type, dst from edge where src = ? union all select '←', type, src from edge where dst = ? and type != 'part-of'",
                      (nid, nid)).fetchall()
    rows.sort(key=lambda r: (r[1] == "part-of", r[1]))
    titles = dict(db.execute("select id, title from node where id in (%s)" % ",".join("?" * len(rows)), [r[2] for r in rows]).fetchall()) if rows else {}
    return [f"{d} {t} {o}" + (f" ({titles[o][:50]})" if o in titles and titles[o] != o else "") for d, t, o in rows[:limit]]


def cmd_find(args):
    ready()
    db = connect()
    hits = query(" ".join(args.terms), args.limit, set(args.kind) if args.kind else None)
    if not hits:
        print("no match")
        return 1
    for h in hits:
        print(f"{h['id']}  [{h['kind']}]  {h['title'][:90]}")
        if h["snippet"] and h["snippet"] != h["title"]:
            print(f"    {h['snippet'][:160]}")
        for n in neighbours(db, h["id"], args.hops * 6):
            print(f"    {n}")
    return 0


def cmd_show(args):
    ready()
    db = connect()
    row = db.execute("select id, kind, path, line, title, body from node where id = ?", (args.id,)).fetchone()
    if not row:
        print("no such node")
        return 1
    print(f"{row[0]}  [{row[1]}]  {row[2]}:{row[3]}\n{row[4]}\n{row[5]}")
    for n in neighbours(db, row[0], 30):
        print(f"  {n}")
    return 0


def cmd_stale(args):
    ready(args.notes)
    db = connect()
    found = 0
    for nid, meta, path in db.execute("select id, meta, path from node").fetchall():
        commits = json.loads(meta).get("commits") or []
        known = [c for c in commits if git("cat-file", "-t", c).strip() == "commit"]
        if not known:
            continue
        base = max(known, key=lambda c: int(git("show", "-s", "--format=%ct", c).strip() or 0))
        targets = [r[0] for r in db.execute("select dst from edge where src = ? and type in ('mentions', 'about')", (nid,))]
        changed = [t for t in targets if (ROOT / t).exists() and (git("log", "-1", "--format=%h", f"{base}..HEAD", "--", t).strip()
                                                                  or git("status", "--porcelain", "--", t).strip())]
        if changed:
            found += 1
            print(f"{nid}: checked at {base}; changed since: {', '.join(changed)}")
    for nid, body, path in db.execute("select id, body, path from node where kind not in ('code', 'wiring', 'config')").fetchall():
        for m in PATHISH.finditer(body):
            ref = m.group(1)
            if "/" in ref and ref.split("/")[0] in ("rules", "knowledge", "tools", "tests", ".claude", "memory") \
               and not (ROOT / ref).exists() and not (ROOT / ".agent" / ref).exists() and "*" not in ref and "<" not in ref:
                found += 1
                print(f"{nid}: points to a missing path: {ref}")
    if not found:
        print("nothing stale")
    return 0


def transcript(path):
    with open(path, errors="replace") as f:
        for n, line in enumerate(f, 1):
            try:
                yield n, json.loads(line)
            except ValueError:
                continue


def human(e):
    if (e.get("origin") or {}).get("kind") == "human" and e.get("type") == "user":
        c = e["message"]["content"]
        return c if isinstance(c, str) else " ".join(x.get("text", "") for x in c if isinstance(x, dict))
    a = e.get("attachment") or {}
    if a.get("type") == "queued_command" and (a.get("origin") or {}).get("kind") == "human":
        return a.get("prompt", "")
    return None


def strip_heredocs(text):
    out, delim = [], None
    for line in text.split("\n"):
        if delim is not None:
            if line.strip() == delim:
                delim = None
            continue
        out.append(line)
        m = OPENER.search(line)
        if m:
            delim = m.group(2)
    return "\n".join(out)


def inside(path):
    real = os.path.realpath(path)
    return real == str(ROOT) or real.startswith(str(ROOT) + os.sep)


def safe_read(path, limit=65536):
    if not inside(path):
        return None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit or info.st_nlink != 1:
            return None
        if os.path.isdir("/proc/self/fd") and not inside(f"/proc/self/fd/{fd}"):
            return None
        chunks, size = [], 0
        while size < limit:
            chunk = os.read(fd, limit - size)
            if not chunk:
                break
            chunks.append(chunk)
            size += len(chunk)
        return b"".join(chunks).decode(errors="replace")
    except OSError:
        return None
    finally:
        os.close(fd)


GUARDED = ROOT / ".claude" / "hooks" / "lessons"


def guarded(lesson):
    return lesson["path"].startswith(str(GUARDED.relative_to(ROOT)) + "/")


def parse_triggers(meta):
    triggers, broken = [], []
    for t in meta.get("trigger", []):
        kind, _, rest = t.partition(" ")
        rest = rest.strip()
        if kind in ("bash", "prompt", "fail", "tool", "reply") and rest and len(rest) <= 300:
            try:
                triggers.append((kind, re.compile(rest)))
            except re.error:
                broken.append(t)
        elif kind in ("edit", "read") and rest:
            triggers.append((kind, rest))
        else:
            broken.append(t)
    return triggers, broken


def lessons(every=False):
    out = []
    dirs = [GUARDED, ROOT / "knowledge" / "lessons", ROOT / "rules", ROOT / ".agent" / "memory"]
    for d in dirs:
        if not d.is_dir() or d.is_symlink() or not inside(d):
            continue
        files = []
        for base, subdirs, names in os.walk(d, followlinks=False):
            subdirs.sort()
            files += [Path(base) / n for n in sorted(names) if n.endswith(".md")]
        for f in files:
            text = safe_read(f)
            if text is None:
                continue
            meta, body = frontmatter(text)
            triggers, broken = parse_triggers(meta)
            if triggers or (every and broken):
                out.append(dict(path=str(f.relative_to(ROOT)), meta=meta, body=body, triggers=triggers, broken=broken))
    return out


EXAMPLE = {"bash": ("PreToolUse", lambda x: {"tool_name": "Bash", "tool_input": {"command": x}}),
           "tool": ("PreToolUse", lambda x: {"tool_name": x}),
           "prompt": ("UserPromptSubmit", lambda x: {"prompt": x}),
           "reply": ("Stop", lambda x: {"last_assistant_message": x}),
           "fail": ("PostToolUseFailure", lambda x: {"error": x}),
           "edit": ("PreToolUse", lambda x: {"tool_name": "Edit", "tool_input": {"file_path": str(ROOT / x)}}),
           "read": ("PreToolUse", lambda x: {"tool_name": "Read", "tool_input": {"file_path": str(ROOT / x)}})}


def listens(event, tool):
    try:
        hooks = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8")).get("hooks", {})
    except (OSError, ValueError, AttributeError):
        return False
    for group in hooks.get(event, []):
        if not any("recall.sh" in str(h.get("command", "")) for h in group.get("hooks", [])):
            continue
        m = str(group.get("matcher", ""))
        if m in ("", "*") or not tool:
            return True
        if re.fullmatch(r"[A-Za-z0-9_\- ,|]+", m):
            if tool in {x.strip() for x in re.split(r"[|,]", m)}:
                return True
        elif re.search(m, tool):
            return True
    return False


def unproven(lesson):
    shots, bad = [], [f"trigger '{t}' does not parse" for t in lesson.get("broken", [])]
    bad += ["unless is empty: it would stand nothing down" for u in lesson["meta"].get("unless", []) if not bare(u)]
    for e in lesson["meta"].get("example", []):
        kind, _, rest = e.partition(" ")
        if kind in EXAMPLE and rest.strip():
            event, data = EXAMPLE[kind]
            shot = data(rest.strip())
            if listens(event, shot.get("tool_name", "")):
                shots.append((event, shot))
            else:
                bad.append(f"example '{e}' is a call recall.sh is not wired to hear")
    for t in lesson["triggers"]:
        one = dict(lesson, triggers=[t])
        if not any(safely_fired(one, event, data, lesson) for event, data in shots):
            bad.append(f"trigger '{t[0]} {getattr(t[1], 'pattern', t[1])}' fires on none of its examples")
    return bad


WHERE = "Stewie isolation: "


def bare(text):
    return text.strip().strip("\"'").rstrip(".").strip()


def spared(lesson, record):
    return any(bare(u) and bare(u) == record for u in lesson["meta"].get("unless", []))


def record_of(line):
    try:
        return record_in(json.loads(line))
    except ValueError:
        return None


def record_in(e):
    a = e.get("attachment") if isinstance(e, dict) and e.get("type") == "attachment" else None
    if not isinstance(a, dict) or a.get("type") != "hook_additional_context":
        return None
    content = a.get("content")
    first = content[0] if isinstance(content, list) and content else content
    return first[len(WHERE):].rstrip(".") if isinstance(first, str) and first.startswith(WHERE) else None


def isolation(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    except (OSError, TypeError, ValueError):
        return ""
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return ""
        with os.fdopen(fd, "rb") as f:
            fd = None
            end = f.seek(0, 2)
            for _ in range(8):
                start = max(0, end - 1048576)
                f.seek(start)
                lines = f.read(end - start).split(b"\n")
                for line in reversed(lines[1:] if start else lines):
                    found = record_of(line.decode(errors="replace")) if WHERE.encode() in line else None
                    if found is not None:
                        return found
                if start == 0:
                    return ""
                end = start + len(lines[0]) if len(lines) > 1 else start
    except OSError:
        return ""
    finally:
        if fd is not None:
            os.close(fd)
    return ""


def fired(lesson, event, data, whole=None):
    tool = data.get("tool_name", "")
    tin = data.get("tool_input") or {}
    command = strip_heredocs(str(tin.get("command", "")))
    if enforced(whole or lesson, event):
        command = QUOTED.sub("''", command)
    for kind, pat in lesson["triggers"]:
        if kind == "bash" and event == "PreToolUse" and tool == "Bash" and pat.search(command):
            return True
        if kind == "tool" and event == "PreToolUse" and pat.fullmatch(tool):
            return True
        if kind == "prompt" and event == "UserPromptSubmit" and pat.search(data.get("prompt", "")):
            return True
        if kind == "reply" and event == "Stop" and not data.get("stop_hook_active") \
           and pat.search(str(data.get("last_assistant_message", ""))):
            return True
        if kind == "fail" and event == "PostToolUseFailure" and pat.search(str(data.get("error", ""))):
            return True
        if kind in ("edit", "read") and event == "PreToolUse":
            want = {"edit": ("Write", "Edit", "MultiEdit", "NotebookEdit"), "read": ("Read",)}[kind]
            fp = tin.get("file_path") or tin.get("notebook_path") or ""
            if tool in want and fp:
                try:
                    rel = str(Path(fp).resolve().relative_to(ROOT.resolve()))
                except ValueError:
                    continue
                if fnmatch.fnmatch(rel, pat):
                    return True
    return False


def heading(line):
    return HEAD.match(line) if len(line) <= 300 else None


def live_line(about):
    m = re.match(r'(\S+)\s+"(.+)"', about)
    if not m or m.group(1) == "CLAUDE.md":
        return ""
    text = safe_read(ROOT / m.group(1))
    for line in (text or "").split("\n"):
        if m.group(2) in line:
            return f"{m.group(1)}: {line.strip().lstrip('-* ')}"[:400]
    return ""


def title_of(lesson):
    return next((heading(line).group(2) for line in unfenced(lesson["body"].split("\n")) if heading(line)), lesson["path"])[:120]


def message(lesson, count):
    meta, body = lesson["meta"], lesson["body"]
    head = title_of(lesson)
    paragraphs = [p for p in body.split("\n\n") if p.strip() and not heading(p.strip().split("\n")[0])]
    text = " ".join(line.strip() for line in (paragraphs[0] if paragraphs else "").split("\n"))[:400]
    lines = [f"Stewie memory, {lesson['path']}: {head}" + (f" (recalled {count}× before)" if count else "")]
    for about in meta.get("about", []):
        live = live_line(about)
        if live:
            lines.append(live)
    if text:
        lines.append(text)
    if count >= 2 and "error" in meta.get("kind", []) and not guarded(lesson):
        lines.append("This is its third time at least: reminding has failed. Stop and escalate it, as lessons/_schema.md says.")
    return "\n".join(lines)


def failure(name, tin, text):
    first = next((line for line in text.split("\n") if line.strip() and not line.startswith("Exit code")), text[:80])
    first = re.sub(r"(/[\w.@-]+)+|\b\d+\b|'[^']*'|\"[^\"]*\"", "_", first)[:90]
    prog = (str(tin.get("command", "")).split() or [""])[0] if name == "Bash" else ""
    return f"{name} {prog}: {first}".strip()


def hits_fd(flags):
    try:
        STORE.mkdir(exist_ok=True)
        d = os.open(STORE, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError:
        return None
    try:
        fd = os.open("hits.jsonl", flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=d)
    except OSError:
        return None
    finally:
        os.close(d)
    info = os.fstat(fd)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        os.close(fd)
        return None
    return fd


def log_open():
    fd = hits_fd(os.O_WRONLY | os.O_APPEND | os.O_CREAT)
    return os.fdopen(fd, "a") if fd is not None else None


def past_hits(session):
    fd = hits_fd(os.O_RDONLY)
    if fd is None:
        return []
    with os.fdopen(fd, "rb") as f:
        f.seek(max(0, os.fstat(f.fileno()).st_size - 400000))
        rows = []
        for line in f.read().decode(errors="replace").split("\n"):
            try:
                row = json.loads(line)
                if isinstance(row, dict):
                    rows.append(row)
            except ValueError:
                continue
        return rows


def clean(text, limit):
    return re.sub(r"[\x00-\x1f\x7f]+", " ", text).replace("BLOCKED by", "blocked by")[:limit]


def enforced(lesson, event):
    return event == "PreToolUse" and guarded(lesson) and "deny" in lesson["meta"].get("enforce", []) \
        and all(kind == "bash" for kind, _ in lesson["triggers"])


def cmd_recall(args):
    try:
        data = json.load(sys.stdin)
        event = data.get("hook_event_name", "")
        session = data.get("session_id", "")
        hits = past_hits(session)
        ls = lessons()
        memo = {}

        def holds(lesson):
            if lesson["meta"].get("unless") and "record" not in memo:
                try:
                    memo["record"] = isolation(str(data.get("transcript_path") or ""))
                except Exception:
                    memo["record"] = ""
            return not spared(lesson, memo.get("record", ""))
        found = [lesson for lesson in ls if enforced(lesson, event) and safely_fired(lesson, event, data) and holds(lesson)]
        if not found:
            found = [lesson for lesson in ls if not enforced(lesson, event) and safely_fired(lesson, event, data) and holds(lesson)]
        agent = str(data.get("agent_id") or "")
        said, notes, deny = [], [], False
        for lesson in found:
            if len(said) >= 3:
                break
            path = lesson["path"]
            strict = enforced(lesson, event)
            before = sum(1 for h in hits if h.get("lesson") == path)
            if once(lesson, event) and any(h.get("lesson") == path and h.get("session") == session
                                           and str(h.get("agent") or "") == agent for h in hits):
                continue
            try:
                said.append(message(lesson, before).replace("BLOCKED by", "blocked by")[:900])
            except Exception:
                continue
            notes.append(path)
            deny = deny or strict
        rows = [dict(lesson=path, denied=deny) for path in notes]
        if event == "PostToolUseFailure":
            sig = failure(data.get("tool_name", ""), data.get("tool_input") or {}, str(data.get("error", "")))
            seen = sum(1 for h in hits if h.get("error") == sig and h.get("session") == session
                       and str(h.get("agent") or "") == agent)
            rows.append(dict(error=sig))
            if seen >= 2:
                said.append(clean(f"Stewie: this error has happened {seen + 1} times in this chat: {sig}", 400)
                            + "\nThe third time an error happens, stop and clear it before other work."
                            " Find its cause; if it is a habit, write a lesson whose trigger catches it.")
        if not rows:
            return 0
        try:
            log = log_open()
            if log:
                with log:
                    for row in rows:
                        log.write(json.dumps(dict(ts=int(time.time()), session=session, agent=agent, event=event,
                                                  tool=data.get("tool_name", ""), **row)) + "\n")
        except Exception:
            pass
        if not said:
            return 0
        text = "\n\n".join(said)[:2000]
        if event == "Stop":
            print("Stewie memory: your reply repeats an error a lesson names. Correct the reply before ending the turn.\n" + text, file=sys.stderr)
            return 2
        if deny:
            print("BLOCKED by memory.py: a lesson the person escalated because reminding did not teach it.\n" + text, file=sys.stderr)
            return 2
        print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}, ensure_ascii=False))
    except Exception:
        return 0
    return 0


def safely_fired(lesson, event, data, whole=None):
    try:
        return fired(lesson, event, data, whole)
    except Exception:
        return False


def once(lesson, event):
    return not enforced(lesson, event) and "every" not in lesson["meta"].get("repeat", [])


def kind_of(lesson):
    return "pointer to" if lesson["path"].startswith("rules/") else "lesson"


def cmd_repeats(args):
    uses, groups, record = {}, {}, ""
    ls = lessons()
    for n, e in transcript(args.transcript):
        found = record_in(e)
        record = record if found is None else found
        msg = e.get("message") or {}
        content = msg.get("content") if isinstance(msg.get("content"), list) else []
        for c in content:
            if not isinstance(c, dict):
                continue
            if c.get("type") == "tool_use":
                uses[c.get("id")] = (c.get("name"), c.get("input") or {})
                data = dict(tool_name=c.get("name"), tool_input=c.get("input") or {})
                for lesson in ls:
                    key = f"{kind_of(lesson)} {lesson['path']}"
                    if not (once(lesson, "PreToolUse") and key in groups) and not spared(lesson, record) \
                       and fired(lesson, "PreToolUse", data):
                        groups.setdefault(key, []).append(n)
            if c.get("type") == "tool_result" and c.get("is_error"):
                raw = c.get("content")
                text = raw if isinstance(raw, str) else " ".join(x.get("text", "") for x in raw or [] if isinstance(x, dict))
                name, tin = uses.get(c.get("tool_use_id"), ("?", {}))
                m = re.search(r"BLOCKED by ([\w.-]+)", text)
                if m and text.startswith("PreToolUse:"):
                    key = f"blocked by {m.group(1)}"
                else:
                    key = f"failed {failure(name, tin, text)}"
                groups.setdefault(key, []).append(n)
                if name == "Bash":
                    data = dict(tool_name="Bash", tool_input=tin, error=text)
                    for lesson in ls:
                        key = f"{kind_of(lesson)} {lesson['path']}"
                        if not (once(lesson, "PostToolUseFailure") and key in groups) and not spared(lesson, record) \
                           and fired(lesson, "PostToolUseFailure", data):
                            groups.setdefault(key, []).append(n)
    rows = sorted(((k, v) for k, v in groups.items() if len(v) >= args.min), key=lambda kv: -len(kv[1]))
    for k, v in rows:
        print(f"{len(v):4d}  {k}  (lines {', '.join(map(str, v[:3]))}{', …' if len(v) > 3 else ''})")
    if not rows:
        print("no repetition")
    return 0


def cmd_retro(args):
    for n, e in transcript(args.transcript):
        text = human(e)
        if text and not text.lstrip().startswith(MACHINE):
            print(f"{n}: {' '.join(text.split())[:800]}")
    return 0


DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CORE_WORDS = 300
INDEX_WORDS = 400
ITEM_BYTES = 280
BREAK = re.compile(r"(\S*)[.!?][\"'”’)\]]*\s+([¿¡]|\S)")
ABBREVIATIONS = {"vs", "dr", "dra", "mr", "mrs", "ms", "sr", "sra", "srta", "st", "jr", "prof", "etc", "ej", "no", "nº", "approx", "cf", "fig"}


def statements(item):
    text = re.sub(r"`[^`]*`", "x", item)
    n = 1
    for m in BREAK.finditer(text):
        word, after = m.group(1).strip("\"'“‘(["), m.group(2)
        if not (after in "¿¡" or after[0].isupper()):
            continue
        if len(word) <= 1 or "." in word or word.lower() in ABBREVIATIONS:
            continue
        n += 1
    return n


def memory_dir(arg):
    mem = Path(arg) if arg else ROOT / ".agent" / "memory"
    if os.path.realpath(mem) != os.path.abspath(mem) or not inside(mem):
        raise SystemExit(f"memory: {mem} is outside the copy or reached through a link")
    return mem


def text_of(path):
    return safe_read(path) or ""


def entries(mem):
    out = []
    for d in sorted(p for p in mem.iterdir() if p.is_dir() and not p.is_symlink()):
        schema = d / "_schema.md"
        if safe_read(schema) is None:
            continue
        rules = {k: [x.strip() for v in vs for x in v.split(",") if x.strip()] for k, vs in frontmatter(text_of(schema))[0].items()}
        for f in md_files(d):
            if f.name != "_schema.md":
                out.append((d.name, rules, f))
    return out


UNREADABLE = "cannot be read: over 64 KiB, a link, or not a regular file"
RECORDS = {"clock.tsv"}


def real_date(value):
    import datetime
    try:
        datetime.date.fromisoformat(value)
        return bool(DATE.match(value))
    except ValueError:
        return False


def problems(mem):
    found = []
    if (mem / "MEMORY.md").exists() and not (mem / "core.md").exists():
        return ["this memory is in the old format (MEMORY.md): migrate it only with the person's consent, as CHANGELOG.md says"]
    core = text_of(mem / "core.md") if (mem / "core.md").exists() else None
    if not (mem / "core.md").exists():
        found.append("core.md: missing")
    elif core is None or safe_read(mem / "core.md") is None:
        found.append("core.md: " + UNREADABLE)
    else:
        cmeta, cbody = frontmatter(core)
        if (cmeta.get("format") or [""])[0] != "2":
            found.append(f"core.md: format is {(cmeta.get('format') or ['missing'])[0]}, not 2")
        words = len(cbody.split())
        if words > CORE_WORDS:
            found.append(f"core.md: {words} words, over {CORE_WORDS}; move what is not indispensable to a category")
        section, fenced = False, False
        for line in cbody.split("\n"):
            s = line.rstrip()
            if FENCE.match(s):
                fenced = not fenced
                if section:
                    found.append("core.md: a code block is not an item; move it to a category")
                continue
            if fenced:
                continue
            if s.startswith("## "):
                section = True
            if not section or not s.strip() or heading(s.strip()):
                continue
            item = s[2:].strip() if s.startswith("- ") else None
            if s[:1].isspace():
                found.append(f"core.md: '{s.strip()[:40]}' is indented; the core has no nested items")
            elif item is None and s.strip() in ("-", "*"):
                found.append("core.md: an empty item")
            elif item is None:
                found.append(f"core.md: '{s.strip()[:40]}' is not an item; under a section each line is '- ' and one statement")
            elif len(s.encode()) > ITEM_BYTES:
                found.append(f"core.md: '{item[:40]}' is over {ITEM_BYTES} bytes; split it or move the detail to a category")
            elif statements(item) > 1:
                found.append(f"core.md: '{item[:40]}' holds more than one statement; one per line")
    for f in sorted(mem.iterdir()):
        if f.name.startswith(".") or f.name in RECORDS:
            continue
        if f.is_symlink():
            found.append(f"{f.name}: a link; memory holds files and folders only")
        elif f.is_file() and f.name not in ("core.md", "INDEX.md", ".INDEX.md.new"):
            found.append(f"{f.name}: belongs in a category folder")
        elif f.is_dir() and not (f / "_schema.md").is_file():
            found.append(f"{f.name}/: a folder with no _schema.md")
        elif f.is_dir() and safe_read(f / "_schema.md") is None:
            found.append(f"{f.name}/_schema.md: {UNREADABLE}")
    cats = {cat for cat, _, _ in entries(mem)}
    for cat in cats:
        for base, subdirs, names in os.walk(mem / cat, followlinks=False):
            for n in names + subdirs:
                if n.startswith("."):
                    continue
                p = Path(base) / n
                rel = p.relative_to(mem)
                if p.is_symlink():
                    found.append(f"{rel}: a link; memory holds files and folders only")
                elif p.is_file() and not n.endswith(".md"):
                    found.append(f"{rel}: not a .md file")
    for cat, rules, f in entries(mem):
        rel = f"{cat}/{f.relative_to(mem / cat)}"
        text = safe_read(f)
        if text is None:
            found.append(f"{rel}: {UNREADABLE}")
            continue
        meta = frontmatter(text)[0]
        if meta.get("trigger"):
            triggers, broken = parse_triggers(meta)
            found += [f"{rel}: {p}" for p in unproven(dict(path=rel, meta=meta, body="", triggers=triggers, broken=broken))]
        allowed = set(rules.get("required", [])) | set(rules.get("optional", []))
        for key, values in meta.items():
            if key.startswith("-"):
                found.append(f"{rel}: '{key}' is not key: value; a list goes on one line, comma-separated")
            elif key not in allowed:
                found.append(f"{rel}: {key} is not in {cat}/_schema.md")
            elif len(values) > 1 and key not in rules.get("repeatable", []):
                found.append(f"{rel}: {key} is given {len(values)} times")
        for key in rules.get("required", []):
            if not (meta.get(key) or [""])[0].strip("\"'"):
                found.append(f"{rel}: needs {key}")
        for key, values in rules.items():
            value = (meta.get(key) or [""])[0].strip("\"'")
            if key not in ("required", "optional", "repeatable", "archived") and value and value not in values:
                found.append(f"{rel}: {key} is {value}, not one of {', '.join(values)}")
        for key in ("date", "opened", "closed"):
            value = (meta.get(key) or [""])[0].strip("\"'")
            if value and not real_date(value):
                found.append(f"{rel}: {key} is not a real date as YYYY-MM-DD")
        if cat == "open" and (meta.get("status") or [""])[0].strip("\"'") in ("done", "dropped") and not meta.get("closed"):
            found.append(f"{rel}: a closed item needs closed")
    words = len(catalog_text(mem)[0].split())
    if words > INDEX_WORDS:
        found.append(f"INDEX.md: {words} words, over {INDEX_WORDS}: the open items, with one line for each other category, fill it; close or drop some before opening more")
    if not found and (mem / "INDEX.md").exists() and text_of(mem / "INDEX.md") != catalog_text(mem)[0]:
        found.append("INDEX.md: stale; run memory index")
    return list(dict.fromkeys(clean(p, 300) for p in found))


def plain_text(text, limit):
    return re.sub(r"[\[\]()<>`]", "", clean(text, limit))


def write_index(mem, text):
    d = os.open(mem, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            os.unlink(".INDEX.md.new", dir_fd=d)
        except FileNotFoundError:
            pass
        fd = os.open(".INDEX.md.new", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644, dir_fd=d)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(".INDEX.md.new", "INDEX.md", src_dir_fd=d, dst_dir_fd=d)
    finally:
        os.close(d)


def catalog_text(mem):
    live = {}
    for cat, rules, f in entries(mem):
        meta, body = frontmatter(text_of(f))
        if (meta.get("status") or [""])[0].strip("\"'") in rules.get("archived", []):
            continue
        title = (meta.get("title") or [""])[0].strip("\"'") or next((heading(line).group(2) for line in unfenced(body.split("\n")) if heading(line)), f.stem)
        when = (meta.get("date") or meta.get("opened") or [""])[0].strip("\"'")
        bits = [plain_text(x.strip("\"'"), 40) for x in ((meta.get("status") or [""])[0], when, (meta.get("owner") or [""])[0]) if x]
        line = f"- [{plain_text(title, 120)}]({urllib.parse.quote(str(f.relative_to(mem)))})" + (" · " + " · ".join(bits) if bits else "")
        live.setdefault(cat, []).append((when if real_date(when) else "", str(f.relative_to(mem)), line))

    def render(shown):
        lines = ["# Index", "", "Written by `memory index`, newest first; never edit it by hand.", ""]
        for cat in sorted(live):
            rest = len(live[cat]) - len(shown[cat])
            lines += [f"## {plain_text(cat, 60)}", ""] + [e[2] for e in shown[cat]]
            lines += [f"- {rest} older in `{plain_text(cat, 60)}/`, not listed"] if rest else []
            lines.append("")
        return "\n".join(lines).rstrip() + "\n"

    def newest(items, when=lambda x: x[0][0], path=lambda x: x[0][1]):
        return sorted(sorted(items, key=path), key=when, reverse=True)

    shown = {cat: [e for e, _ in newest((e, cat) for e in v)] if cat == "open" else [] for cat, v in live.items()}
    for e, cat in newest((e, cat) for cat, v in live.items() if cat != "open" for e in v):
        shown[cat].append(e)
        if len(render(shown).split()) > INDEX_WORDS:
            shown[cat].pop()
            break
    return render(shown), sum(len(v) for v in shown.values())


def catalog(mem):
    text, n = catalog_text(mem)
    write_index(mem, text)
    return n


def cmd_index(args):
    mem = memory_dir(args.memory)
    if mem.is_dir() and not mem.is_symlink():
        print(f"listed {catalog(mem)} entries in {mem / 'INDEX.md'}")
    if args.list_only:
        return 0
    n, e = index(args.notes)
    print(f"indexed {n} nodes, {e} edges into {STORE / 'graph.db'}")
    return 0


def cmd_check(args):
    mem = memory_dir(args.memory)
    if not mem.is_dir():
        print(f"no memory at {mem}")
        return 1
    found = problems(mem)
    for p in found:
        print(p)
    print(f"{len(found)} problems" if found else "memory follows its schemas")
    return 1 if found else 0


def cmd_triggers(args):
    found = [f"{lesson['path']}: {p}" for lesson in lessons(every=True) for p in unproven(lesson)]
    for p in found:
        print(p)
    print(f"{len(found)} problems" if found else "every trigger fires on one of its examples")
    return 1 if found else 0


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="memory")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("index")
    p.add_argument("--notes", action="append", default=[])
    p.add_argument("--memory")
    p.add_argument("--list-only", action="store_true")
    p.set_defaults(fn=cmd_index)
    p = sub.add_parser("check")
    p.add_argument("--memory")
    p.set_defaults(fn=cmd_check)
    p = sub.add_parser("find")
    p.add_argument("terms", nargs="+")
    p.add_argument("--limit", type=int, default=5)
    p.add_argument("--kind", action="append")
    p.add_argument("--hops", type=int, default=1)
    p.set_defaults(fn=cmd_find)
    p = sub.add_parser("show")
    p.add_argument("id")
    p.set_defaults(fn=cmd_show)
    p = sub.add_parser("stale")
    p.add_argument("--notes", action="append", default=[])
    p.set_defaults(fn=cmd_stale)
    p = sub.add_parser("repeats")
    p.add_argument("transcript")
    p.add_argument("--min", type=int, default=2)
    p.set_defaults(fn=cmd_repeats)
    p = sub.add_parser("retro")
    p.add_argument("transcript")
    p.set_defaults(fn=cmd_retro)
    p = sub.add_parser("recall")
    p.set_defaults(fn=cmd_recall)
    p = sub.add_parser("triggers")
    p.set_defaults(fn=cmd_triggers)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    try:
        code = main(sys.argv[1:])
        sys.stdout.flush()
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        code = 0
    sys.exit(code)
