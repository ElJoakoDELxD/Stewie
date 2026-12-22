import re
import unicodedata

SUBJECT = (r"\b(?:tests?|suite|bench(?:es)?|ci|lint(?:ers?)?|build|checks?|pipeline|pruebas?|bancos?|compilación"
           r"|chequeos?)\b")
TARGET = (r"\b(?:prs?|pull requests?|branch(?:es)?|commits?|changes?|fix(?:es)?|issues?|releases?|tags?|server|service"
          r"|site|deploy(?:ment)?|ramas?|cambios?|arreglos?|versión|servidor|servicio|sitio|despliegue)\b")
GAP = r"(?:[^.,;:!?\n]|\.(?=\S)){0,40}?"
SENT = r"(?:pushed|merged|deployed|published|released|committed)"
SENT_ES = r"(?:subid|pushead|fusionad|mergead|desplegad|publicad|commitead)[oa]s?"
ADVERB = r"(?:(?:also|already|just|now|still|all|have|been|ya|también|todos?|todas?|recién) )*"
CHECKS = re.compile("|".join([
    SUBJECT + GAP + r"\b(?:pass(?:es|ed)?\b(?! (?:the|an?|it|its|to|by|as|through|over)\b)|succeed(?:s|ed)?\b"
    r"|(?:is|are|was|were|stays?) " + ADVERB + r"(?:green|clean|passing)\b)",
    SUBJECT + GAP + r"\b(?:(?:pasan?|pasó|pasaron)\b(?! (?:a|al|de|por|el|la|los|las|un|una)\b)|en verde\b|(?:está|quedó) limpi[oa]\b)",
    r"\b(?:ran|reran|corrí|ejecuté)\b" + GAP + SUBJECT,
    SUBJECT + r"[^\s:|]*\s*[:|]\s*(?:all )?(?:pass(?:es|ed)?|green|ok|pasan?|en verde)\b",
    r"\b\d+ passed\b|\ball pass(?:ed)?\b(?! (?:the|an?|it|to|by)\b)|\b(?:all|everything is) green\b|\btodo (?:está |quedó )?en verde\b"]))
REMOTE = re.compile("|".join([
    r"\b(?:i|we|i've|we've) " + ADVERB + SENT + r"\b|^" + SENT + r"\b",
    TARGET + GAP + r"\b(?:is|are|was|were|has been|have been) " + ADVERB
    + "(?:" + SENT + r"|open|closed|live|up|down|running|online|offline|up to date)\b",
    r"\b(?:subí|pusheé|fusioné|desplegué|publiqué|commiteé|hice (?:el )?(?:push|commit|merge))\b",
    TARGET + GAP + r"\b(?:está|están|quedó|quedaron|fue|fueron) " + ADVERB
    + "(?:" + SENT_ES + r"|abiert[oa]s?|cerrad[oa]s?|arriba|caíd[oa]s?|activ[oa]s?|en línea|al día)\b"]))
DONE = re.compile(r"\b(?:i|we|i've|we've) " + ADVERB + r"(?:verified|checked|tested|confirmed|inspected|reviewed)\b"
                  r"|^(?:verified|tested|confirmed|verificado|comprobado)\b"
                  r"|\b(?:verifiqué|comprobé|revisé|probé|confirmé|inspeccioné)\b")
KINDS = (("checks", CHECKS), ("remote", REMOTE), ("done", DONE))

HEDGE = re.compile(
    r"\b(?:unverified|untested|unchecked|probably|likely|assum\w+|expect\w*|believe|i think|according to|says?|said|reports?"
    r"|reported|earlier|previous(?:ly)?|before|(?:not|never|\w+n't|without) (?:yet |been |able to )*(?:verif|check|test|r[ua]n|confirm)\w*"
    r"|sin (?:verificar|comprobar|probar|correr)|según|probablemente|supongo|asumo|creo|espero|parece|dice|dijo|antes|anterior"
    r"|(?:no|nunca) (?:lo |la |los |las |se |he |pude |está |están )*(?:verific|verifiq|comprob|revis|prob|corr|ejecut|sub|pushe|fusion|despleg|public|commit)\w*)\b")
CONDITION = re.compile(r"\b(?:if|when|whenever|once|until|unless|whether|only|every time|si|cuando|una vez|hasta|salvo|solo|sólo|cada vez)\b")
MODAL = re.compile(r"\b(?:should|would|could|might|must|may|will|can|cannot|never|need|needs|let|make (?:sure|the|these|all|it|them)|watch|ensure|to be"
                   r"|debe|deben|debería|deberían|puede|pueden|podría|podrían|va a|van a|voy a|nunca|para que)\b")
FENCED = re.compile(r"^[ \t]*(```|~~~).*?(?:^[ \t]*\1|\Z)", re.S | re.M)
ASIDE = re.compile(r"^[ \t]*>.*$|\"[^\"\n]*\"|“[^”\n]*”|«[^»\n]*»", re.M)
CODE = re.compile(r"`([^`\n]*)`")
SENTENCE = re.compile(r"(?<=[.!?;])\s+|\n+")
LEAD = re.compile(r"^(?:[-*•|#>\s]|\d+[.)]\s|\[[ x]\])+")

MESSAGE = re.compile(r"(?:-\w*m|--message|--body|--title|--notes|\becho|\bprintf)[ =]*(?:'[^']*'|\"(?:[^\"\\]|\\.)*\")")
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?(?:^\s*\2\s*$|\Z)", re.S | re.M)
SEGMENT = re.compile(r"[;&|\n]+")
ASSIGN = re.compile(r"^(?:[\s({!]|\w+=\S*\s)+")
LOCAL = frozenset(("ls cd echo printf mkdir cp mv rm chmod touch find wc sed awk diff cat head tail grep rg sort uniq cut tr "
                   "pwd which test [ export set source sleep true pip pip3 #").split())
RUNNER = re.compile(r"(?:python[\d.]*|node|ruby|perl|bash|sh|zsh|env|time|timeout|xargs|sudo|nohup|curl|wget)")
RUNS = re.compile(r"test|spec|bench|lint|check|build|make|compile|suite|verify|validate|run|ruff|mypy|\bci\b|api\.github", re.I)
RESULT = re.compile(r"log|result|report|output|junit|\bci\b", re.I)
COMMIT = re.compile(r"\bgit (?:-\S+ \S+ )*commit\b[^;&|\n]*")
GIT_STATE = re.compile(r"\b(?:push|fetch|pull|ls-remote|status|log|merge|commit|tag|branch|rev-parse|rev-list|show-ref|remote)\b")
FAILS = re.compile(r"\b[1-9]\d* (?:failed|failures?|errors?|failing)\b", re.I)
PUSH = re.compile(r"\bpush|\bsub[ií]|\bmerge|\bfusion|\bpublish|\bpubli[cq]|\bdeploy|\bdespl[ie]", re.I)
READS = ("Read", "Grep", "Glob")
INERT = ("Edit", "Write", "MultiEdit", "NotebookEdit", "ToolSearch", "Skill", "TodoWrite", "TaskCreate", "TaskUpdate",
         "TaskList", "AskUserQuestion", "EnterPlanMode", "ExitPlanMode", "MarkChapter", "SendUserFile")


def claims(text):
    text = unicodedata.normalize("NFC", text).replace("’", "'")
    text = CODE.sub(lambda m: " " if re.search(r"\s", m.group(1)) else m.group(1), FENCED.sub("\n", text))
    text = ASIDE.sub(" ", text).replace("**", "")
    for raw in SENTENCE.split(text):
        shown = LEAD.sub("", raw).strip()
        low = shown.casefold()
        if not low or low.endswith("?") or HEDGE.search(low):
            continue
        for kind, pattern in KINDS:
            m = pattern.search(low)
            if m:
                before = low[:m.end()]
                clause = re.split(r"[,:(—]", low[:m.start()])[-1] + m.group(0)
                if not CONDITION.search(before) and not MODAL.search(clause):
                    yield kind, shown
                break


def segments(command):
    command = MESSAGE.sub(" ", HEREDOC.sub(r"\3\n", command))
    for part in SEGMENT.split(command):
        part = ASSIGN.sub("", part + " ").strip()
        if part:
            yield part.split()[0].rsplit("/", 1)[-1], part


def ran(kind, command):
    for prog, part in segments(command):
        if kind == "checks":
            if prog in LOCAL or prog == "git":
                hit = RESULT.search(part)
            else:
                hit = not RUNNER.fullmatch(prog) or RUNS.search(part)
        else:
            hit = GIT_STATE.search(part) if prog == "git" else prog not in LOCAL
        if hit:
            return True
    return False


def backs(kind, shown, name, tin, output):
    if name in INERT or (kind == "checks" and FAILS.search(output)):
        return False
    if kind == "done":
        return True
    if name == "Bash":
        command = str(tin.get("command") or "")
        return ran(kind, COMMIT.sub(" ", command) if kind == "remote" and PUSH.search(shown) else command)
    if name in READS:
        return kind == "checks" and bool(RESULT.search(str(tin.get("file_path") or tin.get("path") or "")))
    return True


def unbacked(text, asked, calls):
    known = {kind for kind, _ in claims(asked)}
    out = []
    for kind, shown in claims(text):
        if kind not in known and not any(backs(kind, shown, *call) for call in calls):
            out.append(shown)
    return out
