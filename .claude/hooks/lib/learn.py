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
review = _load("review")

BODY = re.compile(r"<message ([^>]*)>(.*?)</message>", re.S)
BLOCK = re.compile(r"BLOCKED by ([\w.-]+)")
CORRECTION = re.compile(
    r"\b(no es|no era|eso no|asi no|esta mal|incorrect[oa]|te dije|te pedi|otra vez|de nuevo|en vez de"
    r"|en lugar de|olvidaste|te falto|no hiciste|por que no|deja de|no hagas|equivocad[oa]"
    r"|estas? segur[oa]|quise decir|me referia|no te pedi|are you sure|i meant|i didn'?t ask"
    r"|wrong|not what i|i said|i told you|i asked|again|instead|you forgot|you missed|incorrect"
    r"|why did you|why didn'?t you|don'?t|stop doing|that'?s not)\b")
WORD = re.compile(r"\w+")
QUESTION = re.compile(r"¿|\w[)\"'»]*\?(?=\s|$)")
SPENDS = ("Agent", "Task", "Workflow", "mcp__claude-code-remote__create_session")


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


def turn_at(n, asked):
    return {"line": n, "asked": asked, "calls": [], "arrived": False, "reply": "", "unverified": []}


def spoken(e):
    content = (e.get("message") or {}).get("content") if e.get("type") == "assistant" else None
    return "\n".join(c.get("text") or "" for c in content if isinstance(c, dict) and c.get("type") == "text") \
        if isinstance(content, list) else ""


def outcome(name, tin, text, failed):
    m = BLOCK.search(text) if failed and text.startswith("PreToolUse:") else None
    return "blocked by " + m.group(1) if m else "failed " + memory.failure(name, tin, text) if failed else ""


def scan(path):
    turns, uses = [turn_at(0, "")], {}
    try:
        for n, e in memory.transcript(path):
            if not isinstance(e, dict):
                continue
            text = principal(e)
            if text is not None:
                turns.append(turn_at(n, text))
            elif arrived(e):
                turns[-1]["arrived"] = True
            turns[-1]["reply"] = spoken(e).strip() or turns[-1]["reply"]
            for uid, name, tin in tool_uses(e):
                uses[uid] = (name, tin)
            for uid, failed, text in tool_results(e):
                name, tin = uses.get(uid, ("?", {}))
                turns[-1]["calls"].append({"line": n, "name": name, "input": tin, "failed": failed,
                                           "output": review.clip(text, review.OUTPUT), "what": outcome(name, tin, text, failed)})
    except (OSError, TypeError, ValueError):
        pass
    return turns


def signals(turns, after):
    out, counts = [], {}
    for i, t in enumerate(turns):
        if t["line"] > after:
            if CORRECTION.search(fold(t["asked"])):
                out.append(("correction", i, None, "the person's message at line %d reads as a correction" % t["line"]))
            now = words_of(t["asked"])
            before = ((o, words_of(o["asked"])) for o in turns[1:i]) if len(now) >= 6 else ()
            first = next((o for o, w in before if len(now & w) / len(now | w) >= 0.6), None)
            if first:
                out.append(("repeat", i, first, "the person's message at line %d repeats an earlier request" % t["line"]))
        for c in t["calls"]:
            if c["what"] and c["line"] > after:
                counts.setdefault(c["what"], []).append((i, c))
    for what, hits in sorted(counts.items(), key=lambda kv: -len(kv[1])):
        out.append(("block" if what.startswith("blocked") else "failure", *hits[0],
                    "%s (%d time%s)" % (what, len(hits), "" if len(hits) == 1 else "s")))
    return out


def notes(path, after):
    return [note for _, _, _, note in signals(scan(path), after)]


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


def unbacked(turn):
    if turn["arrived"]:
        return []
    return claims.unbacked(turn["reply"], turn["asked"], [(c["name"], c["input"], c["output"]) for c in turn["calls"] if not c["failed"]])


def size(path):
    try:
        return os.stat(path).st_size
    except OSError:
        return 0


def settled(path, reply):
    turns, seen = scan(path), size(path)
    turns[-1]["reply"] = reply
    for _ in range(4):
        if not unbacked(turns[-1]):
            break
        time.sleep(0.15)
        if size(path) != seen:
            turns, seen = scan(path), size(path)
            turns[-1]["reply"] = reply
    return turns


def exchange(turn, calls):
    return "The person's message:\n%s\n\nThe agent's calls:\n%s\n\nThe agent's reply:\n%s" % (
        review.clip(turn["asked"], review.SAID), review.calls_text(calls), review.clip(turn["reply"], review.SAID))


def candidates(turns, after):
    here, now = len(turns) - 1, turns[-1]
    out = [("claim", here, "The claim: %s\n\n%s" % (review.clip(c, 600), exchange(now, now["calls"])),
            "your claim '%s', which no tool call since the person's message backs" % c[:120]) for c in unbacked(now)[:2]]
    for kind, i, at, note in signals(turns, after):
        t = turns[i]
        if kind == "repeat":
            piece = "The first time.\n%s\n\nNow.\n%s" % (exchange(at, at["calls"][-3:]), exchange(t, t["calls"][-3:]))
        elif at:
            piece = "The calls start with the refused or failed one.\n" + exchange(t, t["calls"][t["calls"].index(at):])
        else:
            piece = "What the agent had said:\n%s\n\n%s" % (review.clip(turns[i - 1]["reply"], review.SAID), exchange(t, t["calls"][-3:]))
        out.append((kind, i, piece, note))
    if now["line"] > after and QUESTION.search(claims.FENCED.sub("", now["asked"])):
        out.append(("question", here, exchange(now, now["calls"][-3:]), "a question of the person left unanswered"))
    spent = [c for c in now["calls"] if c["name"] in SPENDS and c["line"] > after]
    if spent:
        out.append(("cost", here, exchange(now, spent), "a cost spent without asking"))
    if out and review.ready():
        for t in turns[1:-1]:
            t["unverified"] = unbacked(t)
    return [dict(kind=k, history=turns[1:i], piece=p, note=n) for k, i, p, n in out]


def on_stop(data, root):
    if data.get("stop_hook_active"):
        return 0
    path, session = str(data.get("transcript_path") or ""), str(data.get("session_id") or "")
    if not path or not session:
        return 0
    after = reviewed(session)
    if last_line(path) <= after:
        return 0
    items = candidates(settled(path, str(data.get("last_assistant_message") or "")), after)
    if not items:
        return 0
    mark(session, last_line(path))
    found = review.review(items, root, state_path(session).parent)
    if not found:
        return 0
    check = ("For each claim: check it now with a tool, or tell the person that it is unverified, and correct it if it was "
             "wrong. " if any(f.startswith("your claim") for f in found) else "")
    unseen = ("" if review.ready() else "Look also for what leaves no signal: a block routed around, a cost spent without "
              "asking, a question left unanswered. ")
    reason = ("Stewie learning check: this turn holds %s. Before you end the turn, put right what is wrong. %s%sThen decide "
              "whether it teaches a lesson that memory and the rules do not hold yet: the cause, not the symptom. If yes, "
              "write it as %s, and say so in one line. If nothing needed fixing or learning, end the turn and say nothing "
              "about this check." % ("; ".join(found[:6])[:1600], check, unseen, home(root)))
    print(json.dumps({"decision": "block", "reason": reason}))
    return 0


def on_precompact(data, root):
    path, session = str(data.get("transcript_path") or ""), str(data.get("session_id") or "")
    found = notes(path, 0) if path else []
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
    found = notes(path, reviewed(session))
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
    if os.environ.get("STEWIE_REVIEWER"):
        return 0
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
