---
title: Do every open item of the two release issues, in three batches
status: dropped
closed: 2026-12-01
owner: agent
opened: 2026-11-17
source: memory/references/release-items-2026-11-17.md
---
The person asked for every item to be done. Batch 1 (text and documents), batch 2 (sandbox and security, measured first), batch 3 (learning and cost, the forget skill). One pull request per batch into candidate/2.0.0, each with its checks read step by step and a supervisor-tier merge review. Then fold Unreleased into 2.0.0, check that guard-main covers main, the person renames the branch and runs the onboarding test, then the tag. Questions for the person: confirm item 1b (rely on the sandbox, no hook); whether memory/_example stays out of the word count; where batch 2 is measured.

Folded into `open/phase-plan-2026-12.md` on 2026-12-01.
