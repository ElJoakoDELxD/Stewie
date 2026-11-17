---
title: No private agent uses the single-file memory format
status: current
date: 2026-11-17
by: the person
---
The person has created no agent with Stewie, so none uses the old single-file memory (`MEMORY.md`). The migration text and the format-1 support (in `.claude/hooks/lib/memory.py`, `.claude/hooks/anchor.sh`, `rules/starting-a-chat.md`, `.claude/skills/update/SKILL.md`, the CHANGELOG migration block, and one memory bench) can be retired before 2.0.0. A removal is not done by the custodian's own hand: the supervisor tier reasons about it first, and the pre-removal state is kept as a branch `archive/pre-quarantine-<date>` before anything is taken out. Paraphrased, not quoted: the branch is public.
