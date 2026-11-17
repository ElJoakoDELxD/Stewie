---
title: Quarantine plan for the template, from a supervisor-tier read-only review
status: current
date: 2026-11-17
source: read-only review of origin/candidate/2.0.0 and every remote branch, 2026-11-17
---
The person's rules: never delete; isolate instead; the supervisor tier reasons about anything that might be removed; the custodian does not touch files to remove them.

Finding: nothing in the candidate tree should be removed now. Every hook is wired, every bench runs by glob, every config is read by its tool. One misleading leftover (the format-1 `MEMORY.md` migration text) and one misleading structure (`## Unreleased` above `## 2.0.0`, which the release workflow would cut from the notes).

Branches. Unique work that must be archived before any name is touched: `feat/memory-graph` (the only copy of the pre-2.0.0 history, including the commits the decisions file cites), `notes/2.0.0-review` (the approved designs; some listed items are already built, so its claim that none is built is not accurate), `deps/egm` (upstream plugin at a pinned commit, unmodified, plus a 35-line README of review notes; a live dependency of the `egm-*` exemption in `.claude/hooks/delegation-model.sh`), `review/product-1` (a README review, not judged applied). Wholly contained in the candidate, so their names can be retired after archiving: `product/2.0.0`, `feat/session-economy`, `feat/delegation-model`, `fix/chat-label`, `fix/session-link`, and `fix/5s-documents` once no work sits on it; `fix/2.0.0-review` is a redundant stale pointer inside `feat/memory-graph` and must never be merged. `custodian` stays; its `chats/` holds one file named by a raw platform session id from before the hash label.

Mechanism: for each branch, create `archive/<name>` at the same commit, check it with `git rev-parse`, and only later, on the person's yes, delete the original name. Branches, not tags: the update skill fetches every canon tag into every copy, so archive tags would ship the old history to every user, and `attach` lists only `agent/*` and `custodian`. Restore: `git push origin archive/<name>:refs/heads/<name>`. No in-tree `quarantine/` folder: moved files would still be counted in the word budget, linted, scanned and copied into every template copy. A file removal goes in one pull request listing each path with its restore command, after an `archive/pre-quarantine-<date>` branch at the candidate commit.

Unverified GitHub behaviour, to check in its documentation before the rename: whether a rename retargets pull requests, whether it fires a push on the new name (which would run CI and then the release workflow), whether merged pull requests keep their refs after a branch is deleted, whether "Use this template" copies only the default branch.

Decisions for the person: retire the names above after archiving; fold `## Unreleased` into `## 2.0.0`; keep or drop the format-1 migration support (settled by: does any private agent still use the single-file memory); whether the README review is applied; whether to copy `decisions-2.0.0.md` into the custodian's memory.

Done 2026-11-17: `archive/feat/memory-graph`, `archive/notes/2.0.0-review`, `archive/review/product-1` and `archive/deps/egm` were created on origin at the same commits as the originals (verified by hash), at the person's word. Originals untouched. Next: `archive/pre-quarantine-<date>` at the candidate commit before any removal, then the format-1 retirement (see decisions/no-format-1-agents.md), then retire the contained branch names on the person's yes.
