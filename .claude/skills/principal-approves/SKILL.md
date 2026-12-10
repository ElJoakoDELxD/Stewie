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

The hook, not this skill, tests every merge: the repository, green CI, and a `malicious-code-review` of the head that ends in `CLEAN` (details in `CHANGELOG.md`). Name the pull request by number or full URL. A blocked merge does not spend the approval.

An approval is spent when the hook lets an act through, even if something else then stops it, and lapses when any other message arrives first, a relay or report included: review before asking. A batch merges one pull request after another, so no two may edit the same line: each adds `changelog.d/<topic>.md` and never edits `CHANGELOG.md` or the `BASE_*` lines of `tests/sizes.sh`. A conflict after a merge means a shared line was edited: fix that, not the guard. Each pull request spends its own number once; an approval never covers a merge and another kind of act. When you ask for a merge, list every pending pull request with one line on what it brings and its CI and review state; say what the bare command merges.

1. Find what it approves: the named pull requests, the ready ones, or the single other open request. If none is open, ask; do nothing yet.
2. Do only that, one call per act.

Prepare a batch before you ask, in this order:
1. Order the pull requests: dependencies first, then by number.
2. Run `tools/stack-batch.sh BASE BRANCH...`. It groups the pull requests that change the same files. In each group it merges the earlier head into the next, in a local `stack/` branch, and a pull request that shares no file stands alone. It then squash-merges all of them in order into `batch/combined`, as GitHub will. It pushes nothing.
3. Never force-push: it needs its own approval. Push the printed commands. Every new head needs green CI and its own CLEAN `malicious-code-review`. Run `tests/run.sh`, `tests/sizes.sh` and `tests/lint.sh` on `batch/combined`: pull requests with no common file can still break each other.
4. `SQUASH CONFLICT` means a pull request edits lines of an earlier one, and a squash of the earlier one would leave it in conflict. Fold them into one pull request (close the others, name them), or ask the person to allow merge commits for that stack.
5. Ask once. Merge each group's pull requests in order; merge independent pull requests and groups in parallel (calls in one response).
