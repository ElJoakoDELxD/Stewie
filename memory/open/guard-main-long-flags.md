---
title: guard-main may miss long git flags on main
status: open
owner: agent
opened: 2026-11-18
source: .claude/hooks/guard-main.sh:61
---
A supervisor-tier review of batch 1 noted, as possibly older than the batch, that the flag pattern in `.claude/hooks/guard-main.sh` matches short flags only, so `git branch --force main <rev>`, `--delete main` and `--move main x` may not be blocked; pushes to main are blocked at line 59, and git may refuse some of these while main is checked out. Not confirmed. Check it with a bench case before the rename to main, and also match `--force`, `--delete`, `--move` and `--copy`. Belongs in the batch that checks guard-main covers main.
