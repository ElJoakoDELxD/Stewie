---
name: principal-approves
description: The person's approval of one guarded act. Only the person types it; the model never invokes it.
disable-model-invocation: true
argument-hint: "[pull request numbers]"
---
# Principal approves

The person typed this command. It is the only yes that unlocks a guarded act, one that `.claude/hooks/lib/approved.py` holds: a move or push of a shared branch or a tag, a push that rewrites or deletes, a merge of a pull request, a GitHub-tool write to `main` or a shared branch, a `gh` or API write to releases, rulesets, secrets, keys, webhooks, collaborators or the repository, and attaching the custodian; never by a subagent. The hook finds it in the transcript as a turn the person typed. While the sandbox keeps the transcript out of reach, no tool result and no text of the model can stand in for it.

Three forms:

- `/principal-approves` alone approves either the one other guarded act, or the merge of every open pull request that is ready. Ready means: its CI is green, and `malicious-code-review` reported CLEAN on its current head. Merge those, one call each. Skip the others and say why.
- `/principal-approves 13 15` approves the merge of those pull requests only. The same readiness test applies to each. Any other pull request, and any act that is not a merge, stays blocked.
- An argument that is not a list of pull request numbers (`13 x`, `all`) approves nothing, and the hook blocks every act.

An approval is spent when the hook lets an act through, even if something else then stops it. For a merge, each pull request spends its own number once, and the approval never covers a second kind of act. It lapses when any other message arrives first, a relay or report included: review before asking.

When you ask for a merge, list every pending pull request, each with one line on what it brings and its CI and review state. Say which the bare command merges and which numbers to type for fewer. Never list only the ones you want merged.

1. Find what it approves. With numbers, those pull requests. Alone, the open pull requests that are ready, or the one open request that is not a merge. If none is open, ask; do nothing yet.
2. Do what was approved, and only that: one call per act.
