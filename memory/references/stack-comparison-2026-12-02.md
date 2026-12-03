---
title: Stewie's pieces against Anthropic's own stack, a first pass for phase C
status: current
date: 2026-12-02
source: inventory of the template on candidate/2.0.0 at 5e3ef1a plus the fix in pull request 9, judged by the custodian in this chat; not yet checked by a supervisor
links: references/anthropic-practices-2026-12-02.md, open/phase-plan-2026-12.md
---
Test for each piece: what in Anthropic's stack does the same, and if nothing, what in Stewie's situation justifies it. Stewie's situation differs in three ways: one person who does not read the code (no reviewer on every pull request), a public canon, and memory the agent writes itself. A verdict here is a hypothesis; phase C settles each by ablation, quarantine first.

**Same as theirs, keep.** `CLAUDE.md` short at start (5953 bytes); skills for repeated work (handoff, onboard, update, leak-check, 5s); benches and CI as the verification loop; `malicious-code-review` before merge; autosave (work never evaporates); the Bash sandbox kit; the delegation by tier (their subagents with a model each).

**Theirs has no match, but the situation justifies it.** The approval gate for shared branches, merges and tags (`approved.py`, `/principal-approves`), because no second human reviews; server rulesets underneath, which the stress tests showed are the only guard that holds; `agent-permissions.sh` (one chat, one agent, own chat file); the stop guard on memory branches; leak-check (a public canon); the header and clock (the person's own requirement).

**Theirs does it simpler; simplify.** Lessons: theirs is one line in `CLAUDE.md` per mistake; Stewie's has schemas, triggers, a recall hook and escalation to a block. The triggers proved useful today (two fired at the right moment), so keep the trigger, cut the ceremony around it. `approved.py` and `git_calls.py` (600 lines) parse git spellings the server rulesets already stop for shared branches: shrink to what the rulesets do not cover. Memory schemas and categories: theirs is a notes file; keep core and index, test whether the schemas earn their cost.

**Doubtful; ablate first.** The gatekeeper: an agent hook on five PreToolUse matchers and on Stop, so a model call on most tool calls; Claude Code's own permission modes and auto-mode classifier cover much of it; today it blocked correctly twice (an unasked issue and push) and wrongly three times, always the same case: republishing the status page the person asked to keep updated, because it judges only the latest message and cannot see a standing request. The memory graph (`memory.py`): Anthropic chose plain files and grep over indexes. Corrected 2026-12-03 after reading the code: the recall hook does not use the graph; only the commands `memory find`, `show` and `stale` read it, and outside the benches nothing calls them, so the graph serves no running part (an earlier line here said recall used it, asserted without reading). `context.sh` (context warnings) beside Claude Code's own compaction. `delegation-model.sh`, small, but subagent model settings could carry it.

**Taken from the talk for Stewie.** Prompts Stewie writes for subagents (reviewers, gatekeeper, supervisor) put the data inside named XML tags apart from the instructions, which also keeps outside text from reading as orders; static text first and stable so it caches, variable text after; a reminder of the critical rule at the end; examples of hard cases (the gatekeeper's recorded cases already are).
