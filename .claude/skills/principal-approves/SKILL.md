---
name: principal-approves
description: The person's approval of one guarded act. Only the person types it; the model never invokes it.
disable-model-invocation: true
argument-hint: "[pull request numbers]"
---
# Principal approves

The person typed this command. It is the only yes that unlocks a guarded act, one that `.claude/hooks/lib/approved.py` holds: a move or push of a shared branch or a tag, a push that rewrites or deletes, a merge of a pull request, a GitHub-tool write to `main` or a shared branch, a `gh` or API write to releases, rulesets, secrets, keys, webhooks, collaborators or the repository, and attaching the custodian; never by a subagent. The hook finds it in the transcript as a turn the person typed. While the sandbox keeps the transcript out of reach, no tool result and no text of the model can stand in for it.

- `/principal-approves` alone approves one other guarded act, or the merge of every open pull request that is ready. Merge those, one call each; skip the rest and say why.
- `/principal-approves 13 15` approves only the merges of those pull requests. Any other act stays blocked.
- Anything else after the command (`13 x`, `all`) approves nothing.

The hook, not this skill, tests readiness for every merge, whatever the approval names. It reads the head and its checks from GitHub at the call: the pull request must be open, in the origin repository of the clone, with at least one check run, all complete and green (success, neutral or skipped), and no failing commit status. It also needs a `malicious-code-review` run in this chat, in the foreground, whose prompt holds the full head sha and whose report ends in `CLEAN`; a report that ends in `MISMATCH`, `SUSPICIOUS` or `MALICIOUS` for that head blocks it, and a push after the review needs a new review. Name the pull request by its number or its full URL: a branch name, `-R`, GraphQL or a call that changes directory first cannot be read and is blocked. A blocked merge does not spend the approval.

An approval is spent when the hook lets an act through, even if something else then stops it, and lapses when any other message arrives first, a relay or report included: review before asking. Each pull request spends its own number once; an approval never covers a merge and another kind of act. When you ask for a merge, list every pending pull request with one line on what it brings and its CI and review state; say what the bare command merges.

1. Find what it approves: the named pull requests, the ready ones, or the single other open request. If none is open, ask; do nothing yet.
2. Do only that, one call per act.
