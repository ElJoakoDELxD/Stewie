import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import types

SHARED = re.compile(r"^(?:refs/)?(?:heads/)?(?:candidate/.+|custodian)$")
TAG = re.compile(r"^(?:refs/)?tags/.|^v\d+\.\d+")
UNREAD = re.compile(r"[$*?\[]|\{\}|\{[^}]*(?:,|\.\.)[^}]*\}")
CLUSTER = re.compile(r"-[A-Za-z]+")
COMMITTING = {"commit", "merge", "cherry-pick", "revert", "am", "pull", "rebase", "reset"}
MOVED_ENV = re.compile(r"(?:^|[\s;&|(])(?:export\s+)?GIT_(?:DIR|WORK_TREE)=|\benv\s+(?:-\S+\s+)*-C\b|\benv\s+(?:-\S+\s+)*--chdir\b")
VALUED = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}
GUARDED_OPTS = ["--force", "--force-with-lease", "--force-if-includes", "--delete", "--prune", "--mirror", "--all",
                "--branches", "--tags", "--follow-tags"]
APPROVAL = re.compile(r"^\s*<command-message>[^<]*</command-message>\s*<command-name>/principal-approves</command-name>")
CONFIG = re.compile(r"^(?:alias|remote|push|branch|include|includeif)\.", re.I)
ENVCONFIG = re.compile(r"\b(?:GIT_(?:CONFIG|DIR|WORK_TREE|NAMESPACE)\w*|HOME|XDG_CONFIG_HOME)=")
VARPUSH = re.compile(r"(?:^|[\s;&|(])\$\{?\w+\}?(?:\s+-\S+)*\s+push\b")
GH_PATH = re.compile(r"/git/(?:refs|tags)|/merges\b|/merge-upstream\b|/pulls/\d+/(?:merge|update-branch)|/contents/|/releases|/branches/[^/\s]+/(?:rename|protection)"
                     r"|/rulesets\b|/secrets\b|/variables\b|/keys\b|/hooks\b|/collaborators\b|/transfer\b|/actions/permissions\b")
GH_SUB = {("pr", "merge"), ("release", "create"), ("release", "delete"), ("release", "edit"), ("release", "upload"),
          ("release", "delete-asset"), ("repo", "sync"), ("repo", "delete"), ("repo", "rename"), ("repo", "archive"),
          ("repo", "edit"), ("secret", "set"), ("secret", "delete"), ("variable", "set"),
          ("variable", "delete"), ("ruleset", "create"), ("ruleset", "edit"), ("ruleset", "delete")}
HTTP = re.compile(r"(?:^|[\s;&|(])(?:\S*/)?(?:curl|wget|http|https|xh|httpie)\b")
API_HOST = re.compile(r"api\.github\.com|/api/v3\b|github\.com/[^/\s]+/[^/\s]+?(?:\.git)?/git-receive-pack")
HTTP_WRITE = re.compile(r"(?:^|\s)(?:-X\s*|--request[=\s]+|--method[=\s]+)(?!GET\b|HEAD\b)['\"]?[A-Za-z]|(?:^|\s)(?:-d|--data\S*|--json|-F|--form\S*|-T|--upload-file|--post-data|--post-file|--body-data|--body-file)(?:[=\s]|$)"
                        r"|\s(?:POST|PUT|PATCH|DELETE)\s")
GH_REPO = re.compile(r"^/?repos/[^/\s]+/[^/\s]+/?$")
GH_MUTATION = re.compile(r"\b(?:mergePullRequest|enablePullRequestAutoMerge|enqueuePullRequest|createRef|updateRefs?|deleteRef|createCommitOnBranch|mergeBranch)\b")
OPENER = re.compile(r"(?<!<)<<(?!<)-?\s*([\x27\"]?)\\?([A-Za-z_][A-Za-z0-9_]*)\1")
FEEDS = re.compile(r"(?:^|[\s/;&|(])(?:(?:ba|z|k|da)?sh|eval|source|xargs|parallel)\b")
WOKEN = re.compile(r"<message ([^>]*)>([^<]*)</message>")
MCP = re.compile(r"^mcp__.+__([A-Za-z_]+)$")
SYSPATH = "/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin"
BUILTIN = set("""add am annotate apply archive bisect blame branch bundle cat-file check-attr check-ignore checkout
checkout-index cherry cherry-pick clean clone column commit commit-tree config count-objects describe diff
diff-files diff-index diff-tree difftool fetch fetch-pack for-each-ref format-patch fsck gc grep hash-object help
index-pack init interpret-trailers log ls-files ls-remote ls-tree maintenance merge merge-base mergetool mktag mv
name-rev notes pack-objects pack-refs prune pull push range-diff read-tree rebase reflog remote repack replace
rerere reset restore rev-list rev-parse revert rm shortlog show show-ref sparse-checkout stash status stripspace
submodule switch symbolic-ref tag update-index update-ref var verify-commit verify-tag version whatchanged
worktree write-tree""".split())


def load(name):
    path = os.path.join(os.path.dirname(os.path.realpath(__file__)), name + ".py")
    module = types.ModuleType(name)
    with open(path) as f:
        exec(compile(f.read(), path, "exec"), module.__dict__)
    return module


git_calls = load("git_calls")
GIT = shutil.which("git", path=SYSPATH) or "/usr/bin/git"
GH = shutil.which("gh", path=SYSPATH) or "/usr/bin/gh"


def git(where, *args):
    try:
        out = subprocess.run([GIT, "-c", "core.fsmonitor=false", "-C", where, *args], capture_output=True, text=True,
                             timeout=10, env=dict(os.environ, PATH=SYSPATH))
        return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def settings(where):
    out = {}
    for entry in git(where, "config", "--list", "-z").split("\0"):
        key, _, value = entry.partition("\n")
        if key:
            out.setdefault(key.lower(), []).append(value)
    return out


def data_heredocs_removed(text):
    out, delim = [], None
    for line in text.split("\n"):
        if delim is not None:
            if line.strip() == delim:
                delim = None
            continue
        out.append(line)
        m = OPENER.search(line)
        if m and not FEEDS.search(line):
            delim = m.group(2)
    return "\n".join(out)


def push(c, cwd, moved, command):
    where = cwd
    for d in c["C"]:
        where = os.path.join(where, os.path.expanduser(d))
    flags, words, skip = [], [], False
    for a in c["args"]:
        if skip:
            skip = False
        elif a in VALUED:
            skip = True
        elif a.startswith("-"):
            flags.append(a.split("=")[0])
        else:
            words.append(a)
    flags += [o for f in flags if f.startswith("--") and len(f) > 3 for o in GUARDED_OPTS if o.startswith(f) and o != f]
    refs, why = words[1:], []
    remote = words[0] if words else ""
    short = "".join(f[1:] for f in flags if CLUSTER.fullmatch(f))
    if any(f.startswith("--force") for f in flags) or "f" in short or any(r.startswith("+") for r in refs):
        why.append("rewrites history")
    if any(f in ("--delete", "--prune", "--mirror") for f in flags) or "d" in short or any(r.startswith(":") for r in refs):
        why.append("deletes or mirrors refs")
    if any(f in ("--all", "--branches") for f in flags):
        why.append("sends every branch")
    if any(f in ("--tags", "--follow-tags") for f in flags):
        why.append("sends tags")
    if any(CONFIG.match(x) for x in c["c"]) or ENVCONFIG.search(command):
        why.append("is reconfigured on the command line")
    if c.get("stdin") or any(UNREAD.search(w) for w in words):
        why.append("goes to refs that cannot be read before it runs")
    cfg = settings(where)
    if any(k.startswith("remote.") and k.endswith(".mirror") and "true" in v for k, v in cfg.items()):
        why.append("mirrors refs, by git config")
    if "true" in cfg.get("push.followtags", []):
        why.append("sends tags")
    mapped = any(k.startswith("remote.") and k.endswith(".push") for k in cfg)
    upstream = cfg.get("push.default", [""])[-1] in ("upstream", "tracking")
    targets = []
    if not refs or any(r.lstrip("+") in ("HEAD", "@") for r in refs):
        if moved or c["elsewhere"]:
            why.append("goes to a branch that cannot be read before it runs")
        else:
            targets.append(git(where, "symbolic-ref", "--short", "-q", "HEAD"))
            targets.append(git(where, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{push}").split("/", 1)[-1])
            if cfg.get("push.default", [""])[-1] == "matching":
                why.append("sends every matching branch")
    if mapped and any(":" not in r for r in refs or [""]):
        why.append("follows a push refspec in git config")
    for r in refs:
        src, _, dst = r.lstrip("+").rpartition(":") if ":" in r else ("", "", r.lstrip("+"))
        src = src or dst
        if dst in ("HEAD", "@"):
            continue
        targets.append(dst)
        if ":" not in r and upstream:
            targets.append(cfg.get("branch.%s.merge" % src.lower(), [""])[-1])
        if TAG.match(dst) or TAG.match(src) or git(where, "rev-parse", "--verify", "-q", "refs/tags/" + src):
            why.append("sends a tag")
    shared = sorted({t for t in targets if t and SHARED.match(t)})
    if shared:
        why.append("goes to " + ", ".join(shared))
    if remote and UNREAD.search(remote):
        why.append("goes to a remote that cannot be read before it runs")
    return "a push that " + ", ".join(dict.fromkeys(why)) if why else None


PR_VALUED = {"-b", "--body", "-F", "--body-file", "-t", "--subject", "--match-head-commit", "-A", "--author-email"}
PR_BOOLEAN = {"-s", "-m", "-r", "-d", "--squash", "--merge", "--rebase", "--delete-branch", "--auto", "--admin", "--disable-auto"}
PR_URL = re.compile(r"https://github\.com/([^/\s]+)/([^/\s]+)/pull/([0-9]+)/?")
REST_PULL = re.compile(r"(?:https://api\.github\.com)?/?repos/([^/\s?#'\"]+)/([^/\s?#'\"]+)/pulls/([0-9]+)/(merge|update-branch)/?")
LOOSE_PULL = re.compile(r"/pulls/[^/\s]+/(?:merge|update-branch)/?$")
RETARGET_ENV = re.compile(r"\bGH_(?:REPO|HOST)=")
ORIGIN = re.compile(r"(?:https://(?:[^@/\s]+@)?github\.com/|git@github\.com:|ssh://git@github\.com/"
                    r"|https?://(?:[^@/\s]+@)?(?:127\.0\.0\.1|localhost)(?::[0-9]+)?/git/)([^/\s]+)/([^/\s]+?)(?:\.git)?/?")
HEX40 = re.compile(r"[0-9a-f]{40}")
REVIEWER = "malicious-code-review"
HANDBACK = re.compile(r"\s*This agent's report was delivered to you as a message from \"([0-9a-z]{6,64})\" \(its SubagentHandback call\)")
GREEN = {"success", "neutral", "skipped"}
REQUIRED = ("check",)
CONDITIONAL = ("mutation", (".claude/hooks/", ".claude/settings.json", ".github/workflows/mutation.yml", "tools/", "tests/",
                            "knowledge/lessons/", "rules/", "memory/_example/"))
PIN = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")


class Act(str):

    def __new__(cls, text, kind=None, number=None, repo=None, moved=False):
        self = super().__new__(cls, text)
        self.kind, self.number, self.repo, self.moved = kind, number, repo, moved
        return self


def merge_act(number, repo=None, moved=False, kind="merge"):
    ok = re.fullmatch(r"[0-9]+", str(number)) is not None
    what = "a merge of" if kind == "merge" else "a branch update of"
    return Act(what + (" pull request #%s" % number if ok else " a pull request"), kind, str(number) if ok else None, repo, moved)


def pr_merge_target(args):
    target, skip = None, False
    for a in args:
        if skip:
            skip = False
        elif a in PR_VALUED:
            skip = True
        elif a.startswith("-") and a not in PR_BOOLEAN:
            return None, None
        elif not a.startswith("-") and target is None:
            if re.fullmatch(r"[0-9]+", a):
                target = (a, None)
            elif PR_URL.fullmatch(a):
                owner, repo, number = PR_URL.fullmatch(a).groups()
                target = (number, owner + "/" + repo)
            else:
                return None, None
    return target or (None, None)


def gh(words, command, moved=False):
    head, i, retargeted = [words[0]], 1, bool(RETARGET_ENV.search(command))
    while i < len(words) and words[i].startswith("-"):
        retargeted = True
        i += 1 if "=" in words[i] or words[i] not in ("-R", "--repo", "--hostname") else 2
    words = head + words[i:]
    if words[1:2] == ["pr"]:
        j = 2
        while j < len(words) and words[j].startswith("-"):
            retargeted = True
            j += 1 if "=" in words[j] or words[j] not in ("-R", "--repo") else 2
        words = words[:2] + words[j:]
    if retargeted and words[1:3] == ["pr", "merge"]:
        return merge_act(None)
    if words[1:3] == ["pr", "merge"]:
        number, repo = pr_merge_target(words[3:])
        return merge_act(number, repo, moved)
    if tuple(words[1:3]) in GH_SUB or words[1:3] == ["repo", "deploy-key"] and words[3:4] in (["add"], ["delete"]):
        return "gh " + " ".join(words[1:3]) + ", a merge, release, or change to the repository, its rules or its secrets"
    if words[1:2] != ["api"]:
        return None
    rest = words[2:]
    method, write, paths, files = None, False, [], False
    i = 0
    while i < len(rest):
        w = rest[i]
        m = re.fullmatch(r"(?:-X|--method)(?:=)?(\w*)", w)
        if m:
            method = (m.group(1) or (rest[i + 1] if i + 1 < len(rest) else "")).upper()
            i += 1 if m.group(1) else 2
            continue
        if re.match(r"-[fF]|--field|--raw-field|--input", w):
            write = True
            files = files or w.startswith("--input") or "=@" in w or (w in ("-F", "--field") and i + 1 < len(rest) and "=@" in rest[i + 1])
            i += 1 if (w.startswith("--") and "=" in w) or len(w) > 2 and not w.startswith("--") else 2
            continue
        if not w.startswith("-"):
            paths.append(w)
        i += 1
    if method:
        write = method != "GET"
    if not write:
        return None
    if any("$" in p for p in paths):
        if any(re.search(r"pulls/\S*(?:merge|update-branch)", p) for p in paths):
            return merge_act(None)
        return "a write through gh api to an endpoint that cannot be read"
    if any(p.strip("/") == "graphql" for p in paths):
        if re.search(r"\b(?:mergePullRequest|enablePullRequestAutoMerge|enqueuePullRequest)\b", command):
            return merge_act(None)
        if files or GH_MUTATION.search(command):
            return "a merge or ref change through gh api graphql"
        return None
    branch = re.search(r"\bbranch=([\w./-]+)", " ".join(rest))
    for p in paths:
        m = REST_PULL.fullmatch(p)
        if m:
            owner, repo, number, what = m.groups()
            where = None if (owner, repo) == ("{owner}", "{repo}") else owner + "/" + repo
            if retargeted or any(w.startswith("--hostname") for w in rest):
                return merge_act(None)
            return merge_act(number, where, moved, "merge" if what == "merge" else "update")
        if LOOSE_PULL.search(re.split(r"[?#]", p)[0]):
            return merge_act(None)
        if "/contents/" in p and branch and not (SHARED.match(branch.group(1)) or branch.group(1) == "main"):
            continue
        if GH_PATH.search(p) or (method in ("PATCH", "PUT", "DELETE", "POST") and GH_REPO.match(p)):
            return "a write through gh api to refs, merges, releases, files, the repository, its rules or its secrets"
    return None


def commit(c, cwd, moved, command, sub):
    args = c["args"]
    operands = [a for a in args if not a.startswith("-")]
    if args[:1] and args[0] in ("--abort", "--quit", "--show-current-patch", "--edit-todo") or args == ["--dry-run"]:
        return None
    if sub == "reset" and not any(a in ("--hard", "--soft", "--mixed", "--keep", "--merge") for a in args) \
       and (not operands or "--" in args and args.index("--") < len(args) and all(args.index(o) > args.index("--") for o in operands)):
        return None
    if sub == "pull" and args == ["--ff-only"]:
        return None
    if moved or c["elsewhere"] or c.get("stdin") or any(UNREAD.search(d) for d in c["C"]) or MOVED_ENV.search(command):
        return ("a commit whose branch cannot be checked, since the call changes directory or reads stdin first "
                "(expected: the same commit, run alone where it lands, passes without approval),")
    where = cwd
    for d in c["C"]:
        where = os.path.join(where, os.path.expanduser(d))
    branches = [git(where, "symbolic-ref", "--short", "-q", "HEAD")]
    for state in ("rebase-merge/head-name", "rebase-apply/head-name"):
        path = git(where, "rev-parse", "--path-format=absolute", "--git-path", state)
        try:
            with open(path) as f:
                branches.append(f.read().strip())
        except OSError:
            pass
    if sub == "rebase":
        branches += operands
    shared = [b for b in branches if b and SHARED.match(b)]
    if not shared:
        return None
    top = os.path.realpath(git(where, "rev-parse", "--show-toplevel") or where)
    common = git(where, "rev-parse", "--path-format=absolute", "--git-common-dir")
    agent = os.path.realpath(os.path.join(os.path.dirname(common), ".agent")) if common else ""
    if shared == ["custodian"] and top == agent:
        return None
    return "a commit to " + ", ".join(shared)


def moves_shared_ref(sub, args):
    operands = [a for a in args if not a.startswith("-")]
    if sub == "branch":
        moving = any(a in ("-f", "--force", "-m", "-M", "-c", "-C", "-d", "-D", "--delete", "--move", "--copy") for a in args)
        return moving and any(SHARED.match(o) for o in operands)
    if sub == "update-ref":
        return "--stdin" in args or any(SHARED.match(o) or o == "HEAD" for o in operands[:1])
    if sub == "symbolic-ref":
        return len(operands) >= 2 and bool(SHARED.match(operands[1]))
    if sub in ("fetch", "pull"):
        dsts = [o.lstrip("+").rpartition(":")[2] for o in operands if ":" in o]
        return any(SHARED.match(d) or "*" in d for d in dsts)
    return False


def custodian_branch(sub, args):
    if sub == "worktree":
        if args[:1] != ["add"]:
            return False
        args = args[1:]
    if "--" in args and sub == "checkout":
        return False
    created = [(a, args[i + 1]) for i, a in enumerate(args[:-1]) if a in ("-b", "-B", "-c", "-C", "--create", "--force-create", "--orphan")]
    if created:
        return any(SHARED.match(b) and ("custodian" in b or f in ("-B", "-C", "--force-create")) for f, b in created)
    operands = [a for a in args if not a.startswith("-")]
    return bool(operands) and operands[-1] in ("custodian", "heads/custodian", "refs/heads/custodian")


def bash(command, cwd):
    acts = []
    text = command
    try:
        progs, calls = git_calls.programs(text), git_calls.analyse(text)
    except ValueError:
        text = data_heredocs_removed(text)
        try:
            progs, calls = git_calls.programs(text), git_calls.analyse(text)
        except ValueError:
            if re.search(r"\bgit\b[^\n]*\bpush\b|send-pack|http-push|\bgh\s+api\b|\battach\b", text):
                acts.append("a command that cannot be read and names a push, gh api or attach")
            elif re.search(r"\bgit\b[^\n]*\b(?:commit|merge|rebase|reset|pull|cherry-pick|revert|am|update-ref|branch|fetch|symbolic-ref)\b", text) \
                    and SHARED.match(git(cwd, "symbolic-ref", "--short", "-q", "HEAD")):
                acts.append("a command that cannot be read and may move a shared branch")
            return acts
    if VARPUSH.search(text):
        acts.append("a push through a variable")
    if HTTP.search(text) and API_HOST.search(text) and HTTP_WRITE.search(text):
        found = list(REST_PULL.finditer(text))
        if len(found) == 1 and "api.github.com" in text:
            owner, repo, number, what = found[0].groups()
            acts.append(merge_act(number, owner + "/" + repo, False, "merge" if what == "merge" else "update"))
        elif found or re.search(r"/pulls/[^/\s]+/(?:merge|update-branch)\b|\bauto_merge\b", text):
            acts.append(merge_act(None))
        else:
            acts.append("a write to GitHub's API over HTTP")
    try:
        moved = any(p["words"][0].split("/")[-1] in ("cd", "pushd", "popd") for p in git_calls.programs(data_heredocs_removed(text)))
    except ValueError:
        moved = any(p["words"][0].split("/")[-1] in ("cd", "pushd", "popd") for p in progs)
    for p in progs:
        words = p["words"]
        prog = words[0].split("/")[-1]
        if prog in ("cd", "pushd", "popd"):
            pass
        elif prog == "attach" and words[1:2] == ["custodian"]:
            acts.append("attaching the custodian")
        elif prog == "gh":
            act = gh(words, text, moved)
            if act:
                acts.append(act)
    for c in calls:
        sub, args = c["sub"], c["args"]
        if sub not in BUILTIN:
            alias = next((x.split("=", 1)[1] for x in c["c"] if x.lower().startswith("alias." + sub.lower() + "=")), None)
            if alias is None:
                where = cwd
                for d in c["C"]:
                    where = os.path.join(where, os.path.expanduser(d))
                alias = git(where, "config", "--get", "alias." + sub)
            first = re.sub(r"^!\s*(?:\S*/)?git\s+", "", (alias or "").strip()).lstrip("!").split()[:1]
            if first and first[0] in COMMITTING:
                sub = first[0]
        if sub in COMMITTING:
            act = commit(c, cwd, moved, text, sub)
            if act:
                acts.append(act)
        if sub == "push":
            act = push(c, cwd, moved, text)
            if act:
                acts.append(act)
        elif re.search(r"[$`{]", sub):
            acts.append("a git command whose name cannot be read before it runs")
        elif sub in ("send-pack", "http-push"):
            acts.append("a push through plumbing")
        elif moves_shared_ref(sub, args):
            acts.append("moving a shared branch without a commit")
        elif sub in ("worktree", "checkout", "switch") and custodian_branch(sub, args):
            acts.append("checking out the custodian")
        elif sub == "rebase":
            for i, a in enumerate(args):
                script = args[i + 1] if a in ("-x", "--exec") and i + 1 < len(args) else a[7:] if a.startswith("--exec=") else None
                if script:
                    acts += bash(script, cwd)
        elif sub not in BUILTIN:
            alias = next((x.split("=", 1)[1] for x in c["c"] if x.lower().startswith("alias." + sub.lower() + "=")), None)
            if alias is None:
                where = cwd
                for d in c["C"]:
                    where = os.path.join(where, os.path.expanduser(d))
                alias = git(where, "config", "--get", "alias." + sub)
            if alias and re.search(r"\bpush\b|send-pack|http-push", alias):
                acts.append("a push through the alias git " + sub)
    return acts


def guarded(tool, tin, cwd):
    if tool == "Bash":
        return bash(str(tin.get("command", "")), cwd)
    m = MCP.match(tool or "")
    if not m:
        return []
    name, branch = m.group(1), str(tin.get("branch") or "")
    if name in ("merge_pull_request", "enable_pr_auto_merge", "update_pull_request_branch"):
        owner, repo = tin.get("owner"), tin.get("repo")
        where = owner + "/" + repo if isinstance(owner, str) and isinstance(repo, str) and owner and repo else "?"
        number = tin.get("pullNumber") or tin.get("pull_number") or tin.get("number")
        return [merge_act(number, where, False, "update" if name == "update_pull_request_branch" else "merge")]
    if name in ("push_files", "create_or_update_file", "delete_file") and (not branch or branch == "main" or SHARED.match(branch)):
        return ["a write to " + (branch or "the default branch")]
    if name == "create_branch" and SHARED.match(branch):
        return ["creating " + branch]
    return []


def human(e):
    if e.get("type") == "user" and (e.get("origin") or {}).get("kind") == "human" and not e.get("isMeta"):
        return True
    a = e.get("attachment") or {}
    return a.get("type") == "queued_command" and (a.get("origin") or {}).get("kind") == "human"


def relayed(e):
    a = e.get("attachment") or {}
    kind = (e.get("origin") or {}).get("kind") if e.get("type") == "user" else (a.get("origin") or {}).get("kind")
    return bool(kind) and kind != "human"


def scope(text):
    words = [w for w in re.split(r"[\s,]+", text.strip()) if w]
    if not words:
        return None
    if not all(re.fullmatch(r"#?[1-9][0-9]{0,8}", w) for w in words):
        return False
    return {int(w.lstrip("#")) for w in words}


def woken(content):
    if not content.lstrip().startswith("<wake ") or content.count("<message ") != 1:
        return True
    m = WOKEN.search(content)
    attrs = dict(re.findall(r'(?:^|\s)([\w-]+)="([^"]*)"', m.group(1))) if m else {}
    typed = m.group(2).strip().split(None, 1) if m else []
    if not (m and attrs.get("from") == "human" and attrs.get("trust") == "principal" and typed[:1] == ["/principal-approves"]):
        return True
    return scope(typed[1] if len(typed) > 1 else "")


def typed(content):
    m = APPROVAL.match(content)
    if not m:
        return True
    rest = re.fullmatch(r"\s*(?:<command-args>([^<]*)</command-args>)?\s*", content[m.end():])
    return scope(rest.group(1) or "") if rest else False


def backwards(f, size=65536):
    end, tail = f.seek(0, 2), []
    while end > 0:
        start = max(0, end - size)
        f.seek(start)
        parts = f.read(end - start).split(b"\n")
        end = start
        if len(parts) == 1 and start > 0:
            tail.append(parts[0])
            continue
        yield parts[-1] + b"".join(reversed(tail))
        yield from reversed(parts[1:-1])
        tail = [parts[0]]
        if start == 0 and len(parts) > 1:
            yield parts[0]


def approval(path):
    with open(path, "rb") as f:
        for raw in backwards(f):
            if b"human" not in raw and b"\"origin\"" not in raw:
                continue
            try:
                e = json.loads(raw.decode("utf-8", "replace"))
            except ValueError:
                continue
            if not isinstance(e, dict):
                continue
            if not human(e):
                if relayed(e):
                    return None
                continue
            content = (e.get("message") or {}).get("content")
            if e.get("type") != "user" or not isinstance(content, str):
                return None
            named = typed(content)
            if named is True:
                named = woken(content)
            uuid = e.get("uuid")
            if named is True or not isinstance(uuid, str) or not uuid:
                return None
            return uuid, named
    return None


def spend(token, merge=None):
    state = os.path.join(os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state"), "stewie")
    os.makedirs(state, mode=0o700, exist_ok=True)
    fd = os.open(os.path.join(state, "approvals-spent"), os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "r+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        spent = f.read().split("\n")
        key = token + ":merge:" + merge if merge else token
        if token in spent or key in spent or (not merge and any(x.startswith(token + ":merge:") for x in spent)):
            return False
        f.seek(0, 2)
        f.write(key + "\n")
        f.flush()
        return True


def origin_repo(cwd):
    m = ORIGIN.fullmatch(git(cwd, "remote", "get-url", "origin"))
    return (m.group(1) + "/" + m.group(2)).lower() if m else None


def pinned_repo():
    guards = os.environ.get("STEWIE_GUARDS")
    if not guards:
        return None
    try:
        with open(os.path.join(os.path.realpath(guards), ".stewie-repo")) as f:
            value = f.read().strip()
    except OSError:
        return "?"
    return value.lower() if PIN.fullmatch(value) else "?"


def api(path):
    try:
        out = subprocess.run([GH, "api", path], capture_output=True, text=True, timeout=10,
                             env=dict(os.environ, PATH=SYSPATH, GH_PROMPT_DISABLED="1", NO_COLOR="1"))
        data = json.loads(out.stdout) if out.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    return data


def ci_problem(repo, number):
    pull = api("repos/%s/pulls/%s" % (repo, number))
    pull = pull if isinstance(pull, dict) else {}
    head = (pull.get("head") or {}).get("sha")
    if not isinstance(head, str) or not HEX40.fullmatch(head):
        return "GitHub did not return the head of pull request #%s, so its checks cannot be read" % number, None
    if pull.get("state") != "open" or pull.get("merged"):
        return "pull request #%s is not open" % number, head
    runs = api("repos/%s/commits/%s/check-runs?per_page=100" % (repo, head))
    runs = runs if isinstance(runs, dict) else {}
    listed, total = runs.get("check_runs"), runs.get("total_count")
    if not isinstance(listed, list) or not isinstance(total, int) or len(listed) != total or not all(isinstance(r, dict) for r in listed):
        return "the checks of head %s cannot be read in full" % head[:7], head
    if not total:
        return "head %s has no CI run" % head[:7], head
    bad = sorted({str(r.get("name")) for r in listed if r.get("status") != "completed" or r.get("conclusion") not in GREEN})
    if bad:
        return "CI is not green on head %s (%s)" % (head[:7], ", ".join(bad)), head
    ran = {r.get("name") for r in listed if isinstance(r.get("app"), dict) and r["app"].get("slug") == "github-actions"
           and r.get("conclusion") == "success"}
    need = list(REQUIRED)
    name, paths = CONDITIONAL
    files = api("repos/%s/pulls/%s/files?per_page=100" % (repo, number))
    if not isinstance(files, list) or not all(isinstance(f, dict) and isinstance(f.get("filename"), str) for f in files):
        return "the files of pull request #%s cannot be read, so the required checks cannot be told" % number, head
    if len(files) >= 100 or any(f["filename"].startswith(paths) for f in files):
        need.append(name)
    missing = [n for n in need if n not in ran]
    if missing:
        return "head %s has no successful GitHub Actions run of the required checks (%s)" % (head[:7], ", ".join(missing)), head
    status = api("repos/%s/commits/%s/status" % (repo, head))
    if not isinstance(status, dict) or (status.get("total_count") and status.get("state") != "success"):
        return "a commit status of head %s is not success" % head[:7], head
    return None, head


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(str(b.get("text", "")) for b in content if isinstance(b, dict))
    return ""


def last_word(text):
    lines = [x.strip(" *`\t") for x in text.splitlines() if x.strip(" *`\t")]
    return lines[-1] if lines else ""


def handed_back(path, agent, call):
    words, record = [], os.path.join(os.path.splitext(path)[0], "subagents", "agent-" + agent)
    try:
        with open(record + ".meta.json", "rb") as f:
            owner = json.load(f)
        if owner.get("agentType") != REVIEWER or owner.get("toolUseId") != call:
            return "SUSPICIOUS"
        with open(record + ".jsonl", "rb") as f:
            for raw in f:
                if b"SubagentHandback" not in raw:
                    continue
                e = json.loads(raw)
                content = (e.get("message") or {}).get("content") if isinstance(e, dict) and e.get("type") == "assistant" else None
                for b in content if isinstance(content, list) else []:
                    if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "SubagentHandback":
                        words.append(last_word(str((b.get("input") or {}).get("message", ""))))
    except (OSError, ValueError, AttributeError):
        return "SUSPICIOUS"
    return "CLEAN" if words and set(words) == {"CLEAN"} else "SUSPICIOUS"


def reviewed(path, sha):
    ids, verdicts = set(), []
    try:
        with open(path, "rb") as f:
            for raw in f:
                if REVIEWER.encode() not in raw:
                    continue
                try:
                    e = json.loads(raw)
                except ValueError:
                    continue
                content = (e.get("message") or {}).get("content") if isinstance(e, dict) and e.get("type") == "assistant" else None
                for b in content if isinstance(content, list) else []:
                    tin = b.get("input") if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") in ("Agent", "Task") else None
                    if isinstance(tin, dict) and tin.get("subagent_type") == REVIEWER and sha in str(tin.get("prompt", "")) and not tin.get("run_in_background") and b.get("id"):
                        ids.add(b["id"])
        if not ids:
            return False
        with open(path, "rb") as f:
            for raw in f:
                if b"tool_result" not in raw or not any(i.encode() in raw for i in ids):
                    continue
                try:
                    e = json.loads(raw)
                except ValueError:
                    continue
                content = (e.get("message") or {}).get("content") if isinstance(e, dict) and e.get("type") == "user" else None
                for b in content if isinstance(content, list) else []:
                    if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in ids:
                        text = text_of(b.get("content"))
                        note = HANDBACK.match(text)
                        verdicts.append(handed_back(path, note.group(1), b.get("tool_use_id")) if note else last_word(text))
    except OSError:
        return False
    return "CLEAN" in verdicts and not {"MISMATCH", "SUSPICIOUS", "MALICIOUS"} & set(verdicts)


def merge_problem(act, cwd, transcript):
    pin = pinned_repo()
    if pin == "?":
        return "the repository these guards were installed for is unreadable (STEWIE_GUARDS is set and its .stewie-repo is missing or invalid). Install the guards again"
    actual = origin_repo(cwd)
    truth = pin or actual
    if not truth:
        return "the origin remote of the working directory is not a GitHub repository it can read, so it cannot tell which repository this is"
    if act.repo == "?":
        return "the call names no repository"
    if act.repo is None:
        if actual != truth:
            return "the origin of the working directory is %s, and the repository of these guards is %s" % (actual or "unreadable", truth)
        if act.moved:
            return "the call changes directory first, so it cannot tell which repository gh will use. Run it alone, or name the pull request by its full URL"
        if [r for r in git(cwd, "remote").split() if r != "origin"]:
            return "this clone has other remotes, so gh may pick another repository. Name the pull request by its full URL"
        if [v for v in git(cwd, "config", "--get-all", "remote.origin.gh-resolved").split() if v.lower() not in ("base", truth)]:
            return "gh is set to resolve this clone to another repository. Name the pull request by its full URL"
    elif act.repo.lower() != truth:
        return "it is in %s, and the repository here is %s" % (act.repo, truth)
    if not act.number:
        return "its number cannot be read (a branch name, a flag, GraphQL or an unreadable path). Name the pull request by its number"
    if act.kind != "merge":
        return None
    problem, head = ci_problem(truth, act.number)
    if problem:
        return problem
    if not reviewed(transcript, head):
        return ("this chat holds no malicious-code-review of head %s that ends in CLEAN. Run the reviewer in the foreground, "
                "with the full head sha in its prompt, on the diff of the pull request; a push after the review needs a new one" % head)
    return None


def main(raw):
    data = json.loads(raw)
    acts = guarded(data.get("tool_name", ""), data.get("tool_input") or {}, data.get("cwd") or ".")
    if not acts:
        return 0
    if data.get("agent_id"):
        print("BLOCKED by approved.py: " + acts[0] + " runs in a subagent. Approvals are typed in the main chat and spent there: "
              "hand the act back to the main chat, which asks the person.", file=sys.stderr)
        return 2
    if len(acts) > 1:
        print("BLOCKED by approved.py: one guarded act per call, and this call has " + str(len(acts)) + ": " + "; ".join(acts) + ". Split it.", file=sys.stderr)
        return 2
    merged = getattr(acts[0], "kind", None) is not None
    number = acts[0].number if merged else None
    if merged:
        why = merge_problem(acts[0], data.get("cwd") or ".", data.get("transcript_path") or "")
        if why:
            print("BLOCKED by approved.py: " + acts[0] + " cannot pass: " + why + ". No approval changes this.", file=sys.stderr)
            return 2
    try:
        found = approval(data.get("transcript_path") or "")
        token, named = found or (None, None)
        if named is False:
            print("BLOCKED by approved.py: the approval names something that is not a pull request number. "
                  "Type /principal-approves alone, or with numbers: /principal-approves 13 15. Nothing is approved.", file=sys.stderr)
            return 2
        if token and named is not None:
            if not merged:
                print("BLOCKED by approved.py: " + acts[0] + " is not a merge, and an approval that names pull requests "
                      "unlocks only their merges. Ask the person for /principal-approves alone.", file=sys.stderr)
                return 2
            if not number or int(number) not in named:
                print("BLOCKED by approved.py: " + acts[0] + " is not among the pull requests the approval names ("
                      + ", ".join("#%d" % n for n in sorted(named)) + ").", file=sys.stderr)
                return 2
        spent = bool(token) and spend(token, (number or "?") if merged else None)
    except OSError:
        spent = False
    if spent:
        return 0
    print("BLOCKED by approved.py: " + acts[0] + " needs the person to type /principal-approves. Each approval unlocks one act, "
          "and lapses when the person sends another message first. Ask them; say what it is for.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raw = sys.stdin.read()
    try:
        sys.exit(main(raw))
    except Exception:
        if re.search(r"\bgit\b|push|merge|attach|\bgh\b|_files?\b|create_branch|custodian", raw):
            print("BLOCKED by approved.py: it could not check this call, which may be a guarded act, so it blocks it.", file=sys.stderr)
            sys.exit(2)
        sys.exit(0)
