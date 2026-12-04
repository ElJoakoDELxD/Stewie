---
title: Trial of a learning review after every reply, by a small-tier subagent
status: open
owner: agent
opened: 2026-12-02
links: decisions/working-principles.md
---
Each reply starts with a small-tier subagent that reads the working method and, verbatim, the person's previous message, the agent's reply and the person's new message (data in XML tags, `NONE` as the expected answer, at most two items: rule, evidence, home). From trial 3, the person's three layers: the small-tier reviewer proposes, its supervisor, one tier up, always runs: it passes or drops each item with a reason and also looks for what the reviewer missed, above all a correction or clarification in the person's new message (from trial 5, after trial 4's empty answer let a direct correction through), and the session's model approves or rejects what passed and logs it below.

Build the exchange file with the tool checks made in that reply, one line each (what was read or run and what it showed), so the supervisor can tell a verified claim from an unverified one (from trial 11, where it could not tell). The loop ran on every reply from trial 1 to 10 and was skipped once, on 2026-12-03's model-switch reply; it was caught the next turn and run late.

Decided before starting: after 20 replies it becomes a standing hook if it brought at least 2 learnings the agent adopted that were not already in the method; with none it is dropped; in between, the person decides. Its token cost per run is logged, since a general-purpose subagent loads about 80 thousand tokens of context.

| # | Date | Items | Adopted | Rejected, why | Tokens |
|---|---|---|---|---|---|
| 1 | 2026-12-02 | 2 | both: the gatekeeper must weigh standing requests (to phase A); a repeated failure is fixed now, not parked (method step 8) | none | 78 thousand |
| 2 | 2026-12-02 | 1 | the rule: a cheap reviewer's finding is a candidate judged by a higher tier, and many help only with differing errors and a judge (method step 4) | its evidence: it said trial 1 was adopted unchecked, but each item was judged with a reason | 82 thousand |
| 3 | 2026-12-02 | 1, filter dropped it | none | name the model of every judge role: evidence misread (the person named it, no failure) and model names are the person's configuration; the session agreed | 83 + 82 thousand |
| 4 | 2026-12-02 | 0 (NONE) | the session found the missed one: worker and supervisor are relative to the task (roles decision) | the reviewer missed a direct correction; fixed at the cause: the supervisor now always runs, and the reviewer checks the person's new message for corrections first | 84 thousand |
| 5 | 2026-12-02 | 1 + 1 found by the supervisor | merged into step 8: a reviewer's miss never excuses the agent, and the agent reports its own failure as its own | the supervisor's claim that no rule was written after trial 4 (the roles rule was) | 83 + 83 thousand |
| 6 | 2026-12-03 | 2 | none: the supervisor dropped both and the session agreed (the first was a new request, not a missed learning; the second is already steps 2 and 9) | both | 83 + 83 thousand |
| 7 | 2026-12-03 | 1 | the supervisor's narrower version: deliver in pieces the person can judge in one sitting, sized by what they review, not by what a subagent reads (method step 3) | the reviewer's wording, which repeated the cost rule already in step 2 | 79 + about 80 thousand |
| 8 | 2026-12-03 | 2 + 1 found by the supervisor | the supervisor's reading-neutral version: mark obsolete in place, propose deletion later (method step 9); its catch that the request has two readings, asked before acting | verify before reading code: already in CLAUDE.md | 79 + 82 thousand |
| 9 | 2026-12-03 | 0, confirmed by the supervisor | none (the session agrees: a choice between offered options, no correction) | none | 83 + 82 thousand |
| 10 | 2026-12-03 | 0, confirmed by the supervisor | none (the session agrees: a request to keep the order, already step 3) | none | 76 + 80 thousand |
| 11 | 2026-12-04 | 1, supervisor dropped it | none: the agent already behaved as intended (an unlisted model changes nothing) and the person only confirmed a test | the reviewer's rule, already in the custodian role, the project rules and step 5 | 81 + 81 thousand |
