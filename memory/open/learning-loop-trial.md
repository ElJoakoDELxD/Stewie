---
title: Trial of a learning review after every reply, by a small-tier subagent
status: open
owner: agent
opened: 2026-12-02
links: decisions/working-principles.md
---
Each reply starts with a small-tier subagent that reads the working method and, verbatim, the person's previous message, the agent's reply and the person's new message (data in XML tags, `NONE` as the expected answer, at most two items: rule, evidence, home). The agent judges each item, adopts or rejects it with a reason, and logs it below.

Decided before starting: after 20 replies it becomes a standing hook if it brought at least 2 learnings the agent adopted that were not already in the method; with none it is dropped; in between, the person decides. Its token cost per run is logged, since a general-purpose subagent loads about 80 thousand tokens of context.

| # | Date | Items | Adopted | Rejected, why | Tokens |
|---|---|---|---|---|---|
| 1 | 2026-12-02 | 2 | both: the gatekeeper must weigh standing requests (to phase A); a repeated failure is fixed now, not parked (method step 8) | none | 78 thousand |
| 2 | 2026-12-02 | 1 | the rule: a cheap reviewer's finding is a candidate judged by a higher tier, and many help only with differing errors and a judge (method step 4) | its evidence: it said trial 1 was adopted unchecked, but each item was judged with a reason | 82 thousand |
