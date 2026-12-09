---
name: principal-approves
description: The person's approval of one guarded act. Only the person types it; the model never invokes it.
disable-model-invocation: true
argument-hint: "[item]"
---
# Principal approves

The person typed this command. It is the only yes that unlocks a guarded act, one that `.claude/hooks/lib/approved.py` holds: a move or push of a shared branch or a tag, a push that rewrites or deletes, a merge of a pull request, a GitHub-tool write to `main` or a shared branch, a `gh` or API write to releases, rulesets, secrets, keys, webhooks, collaborators or the repository, and attaching the custodian; never by a subagent. The hook finds it in the transcript as a turn the person typed. While the sandbox keeps the transcript out of reach, no tool result and no text of the model can stand in for it.

One approval unlocks one act. It is spent when the hook lets the act through, even if something else then stops it, and it lapses when any other message arrives first, a relay or report included: review before asking.

1. Find what it approves. With an argument, it is that pending item. Without one, it is the single open request. If none is open, or several are and no argument names one, ask which; do nothing yet.
2. Do what was approved, and only that, in one call that holds that act alone.
