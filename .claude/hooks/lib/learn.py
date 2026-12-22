import hashlib
import importlib.util
import json
import os
import re
import sys
import tempfile
import time
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name):
    spec = importlib.util.spec_from_file_location("stewie_" + name, HERE / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


memory = _load("memory")
queue = _load("queue")
claims = _load("claims")

BODY = re.compile(r"<message ([^>]*)>(.*?)</message>", re.S)
BLOCK = re.compile(r"BLOCKED by ([\w.-]+)")
CORRECTION = re.compile(
    r"\b(no es|no era|eso no|asi no|esta mal|incorrect[oa]|te dije|te pedi|otra vez|de nuevo|en vez de"
    r"|en lugar de|olvidaste|te falto|no hiciste|por que no|deja de|no hagas|equivocad[oa]"
    r"|estas? segur[oa]|quise decir|me referia|no te pedi|are you sure|i meant|i didn'?t ask"
    r"|wrong|not what i|i said|i told you|i asked|again|instead|you forgot|you missed|incorrect"
    r"|why did you|why didn'?t you|don'?t|stop doing|that'?s not)\b")
WORD = re.compile(r"\w+")


def fold(text):
    text = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in text if not unicodedata.combining(c))


def words_of(text):
    return set(WORD.findall(fold(text)))


def principal(e):
    text = memory.human(e)
    if text is None or not queue.typed(text):
        return None
    if text.lstrip().startswith("<wake "):
        found = BODY.findall(text)
        return found[0][1] if len(found) == 1 else None
    return text


def arrived(e):
    source = e.get("attachment") if e.get("type") == "attachment" else e
    source = source if isinstance(source, dict) else {}
    kind = (source.get("origin") or {}).get("kind")
    return bool(kind) and (kind != "human" or memory.human(e) is not None and principal(e) is None)


def tool_results(e):
    content = (e.get("message") or {}).get("content")
    for c in content if isinstance(content, list) else []:
        if isinstance(c, dict) and c.get("type") == "tool_result":
            raw = c.get("content")
            yield c.get("tool_use_id"), bool(c.get("is_error")), raw if isinstance(raw, str) else " ".join(
                x.get("text", "") for x in raw or [] if isinstance(x, dict))


def tool_uses(e):
    content = (e.get("message") or {}).get("content")
    for c in content if isinstance(content, list) else []:
        if isinstance(c, dict) and c.get("type") == "tool_use":
            yield c.get("id"), c.get("name") or "?", c.get("input") or {}


def scan(path):
    people, failures, uses, turn = [], [], {}, {"calls": [], "arrived": False}
    try:
        for n, e in memory.transcript(path):
            if not isinstance(e, dict):
                continue
            text = principal(e)
            if text is not None:
                people.append((n, text))
                turn = {"calls": [], "arrived": False}
            elif arrived(e):
                turn["arrived"] = True
            for uid, name, tin in tool_uses(e):
                uses[uid] = (name, tin)
            for uid, failed, text in tool_results(e):
                if not failed:
                    if uid in uses:
                        turn["calls"].append(uses[uid])
                    continue
                m = BLOCK.search(text)
                if m and text.startswith("PreToolUse:"):
                    failures.append((n, "blocked by " + m.group(1)))
                else:
                    name, tin = uses.get(uid, ("?", {}))
                    failures.append((n, "failed " + memory.failure(name, tin, text)))
    except (OSError, TypeError, ValueError):
        pass
    return people, failures, turn


def signals(people, failures, after):
    out = []
    for i, (n, text) in enumerate(people):
        if n <= after:
            continue
        if CORRECTION.search(fold(text)):
            out.append("the person's message at line %d reads as a correction" % n)
        now = words_of(text)
        if len(now) >= 6 and any(len(now & words_of(t)) / len(now | words_of(t)) >= 0.6 for _, t in people[:i]):
            out.append("the person's message at line %d repeats an earlier request" % n)
    counts = {}
    for n, what in failures:
        if n > after:
            counts[what] = counts.get(what, 0) + 1
    out += ["%s (%d time%s)" % (what, k, "" if k == 1 else "s") for what, k in sorted(counts.items(), key=lambda kv: -kv[1])]
    return out


def state_path(session):
    folder = Path(tempfile.gettempdir()) / ("stewie-learn-%d" % os.getuid())
    folder.mkdir(mode=0o700, exist_ok=True)
    if folder.is_symlink() or folder.stat().st_uid != os.getuid():
        raise OSError("unsafe state folder")
    return folder / hashlib.sha256(session.encode()).hexdigest()[:24]


def reviewed(session):
    try:
        return int(state_path(session).read_text().strip() or 0)
    except (OSError, ValueError):
        return 0


def mark(session, line):
    try:
        path = state_path(session)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(str(line))
    except OSError:
        pass


def last_line(path):
    try:
        with open(path, "rb") as f:
            return sum(1 for _ in f)
    except OSError:
        return 0


def home(root):
    lessons = root / ".agent" / "memory" / "lessons"
    if lessons.is_dir():
        return "one file in .agent/memory/lessons/ that follows its _schema.md, with a trigger and an example that proves it fires"
    return "the place where this chat keeps its memory, one lesson per file"


def unbacked(text, people, turn):
    if turn["arrived"]:
        return []
    return claims.unbacked(text, people[-1][1] if people else "", turn["calls"])


def size(path):
    try:
        return os.stat(path).st_size
    except OSError:
        return 0


def loose_claims(path, text, people, turn):
    found, seen = unbacked(text, people, turn), size(path)
    for _ in range(4):
        if not found:
            break
        time.sleep(0.15)
        if size(path) != seen:
            seen = size(path)
            people, _, turn = scan(path)
            found = unbacked(text, people, turn)
    return found


def on_stop(data, root):
    if data.get("stop_hook_active"):
        return 0
    path, session = str(data.get("transcript_path") or ""), str(data.get("session_id") or "")
    if not path or not session:
        return 0
    after = reviewed(session)
    people, failures, turn = scan(path)
    loose = []
    if last_line(path) > after:
        loose = loose_claims(path, str(data.get("last_assistant_message") or ""), people, turn)[:2]
    found = ["your claim '%s', which no tool call since the person's message backs" % c[:120] for c in loose]
    found += signals(people, failures, after)
    if not found:
        return 0
    mark(session, last_line(path))
    check = ("For each claim: check it now with a tool, or tell the person that it is unverified, and correct it if it was "
             "wrong. " if loose else "")
    reason = ("Stewie learning check: this turn holds %s. %sBefore you end the turn, look also for what leaves no signal: a "
              "block routed around, a cost spent without asking, a question left unanswered, a term left unexplained; put "
              "right what you find. Then decide whether it teaches a lesson that memory and the rules do not hold yet: the "
              "cause, not the symptom. If yes, write it as %s, and say so in one line. If nothing needed fixing or "
              "learning, end the turn and say nothing about this check." % ("; ".join(found[:6])[:800], check, home(root)))
    print(json.dumps({"decision": "block", "reason": reason}))
    return 0


def on_precompact(data, root):
    path, session = str(data.get("transcript_path") or ""), str(data.get("session_id") or "")
    found = signals(*scan(path)[:2], 0) if path else []
    lines = ["Stewie learning: keep in the summary, briefly, each correction or repeated request from the person, "
             "each blocked call with the rule that blocked it, each error that happened more than once, and each "
             "lesson or memory file this chat wrote, by path. A claim no tool checked stays marked unverified."]
    if found:
        lines.append("Signals in this chat so far, already reviewed up to line %d: %s." % (reviewed(session), "; ".join(found[:30])))
    print("\n".join(lines)[:9000])
    return 0


def on_session_end(data, root):
    path, session = str(data.get("transcript_path") or ""), str(data.get("session_id") or "")
    folder = root / ".agent" / "memory" / "open"
    if not path or not session or not folder.is_dir() or folder.is_symlink():
        return 0
    found = signals(*scan(path)[:2], reviewed(session))
    if not found:
        return 0
    tag = hashlib.sha256(session.encode()).hexdigest()[:8]
    today = time.strftime("%Y-%m-%d", time.gmtime())
    text = ("---\ntitle: Review the learning signals of chat %s\nstatus: open\nowner: agent\nopened: %s\n---\n"
            "# Review the learning signals of chat %s\n\nThe chat ended before a Stop hook could ask about these "
            "signals. For each, decide whether it teaches a lesson memory does not hold yet, write it in `lessons/`, "
            "then close this item.\n\n%s\n" % (tag, today, tag, "\n".join("- " + s for s in found[:20])))
    try:
        fd = os.open(folder / ("learn-%s.md" % tag), os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o644)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
    except OSError:
        return 0
    mark(session, last_line(path))
    return 0


EVENTS = {"Stop": on_stop, "PreCompact": on_precompact, "SessionEnd": on_session_end}


def main():
    try:
        data = json.loads(sys.stdin.read() or "{}")
        if not isinstance(data, dict) or data.get("hook_event_name") not in EVENTS:
            return 0
        root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ".")
        return EVENTS[data["hook_event_name"]](data, root)
    except Exception:
        return 0


if __name__ == "__main__":
    sys.exit(main())
