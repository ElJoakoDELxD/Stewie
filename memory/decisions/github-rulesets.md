---
title: GitHub rulesets guard the main line, the archives and the released versions
status: current
date: 2026-12-01
by: person
source: the person created them in the GitHub web interface, guided step by step in this chat; screenshot of the Rulesets page, all three Active
---
Four rulesets on the canon, each Active, with an empty bypass list (no exception for anyone):
- `Protect the main branch`: the default branch plus the pattern `candidate/*`; restrict deletions, block force pushes, require a pull request (0 approvals; GitHub forbids approving one's own).
- `Keep the archive copies`: the pattern `archive/**/*`; restrict deletions, block force pushes.
- `Keep the custodian memory` (added by the person before 2026-12-02, read through `gh api`): `refs/heads/custodian`; restrict deletions, block force pushes.
- `Keep the released versions` (tags): the pattern `v*`; restrict updates, restrict deletions, block force pushes; creations stay allowed.

`agent/*` and working branches stay unprotected on purpose: the cleaning tool must be able to delete them and rewrite their history, always through command, button, yes; rewriting `custodian` history means pausing its ruleset for a moment, guided. Naming is the protection: a branch that must be protected is named `candidate/<version>` or `archive/<...>`. Why: two stress tests (2026-12-01) showed every local guard can be bypassed or edited by the agent; only server-side rules hold. Confirmed by a screenshot of the Rulesets page. A plainer name than `candidate/` (for example `next/`) is noted for phase C.
