---
title: Simplicity pilot on memory.py and approved.py, 2026-12-03
status: current
date: 2026-12-03
source: four small-tier reviewers (two questions per file: what is not needed, where is the long way round), one supervisor one tier up, judged by the custodian; read-only, nothing run
links: open/phase-plan-2026-12.md, references/stack-comparison-2026-12-02.md
---
Method: per file, two cheap reviewers with different questions so their errors differ; a supervisor checks each finding against the code and callers and sorts it into remove, simplify, fix or keep; the custodian verifies the security finding by reading the lines. Cost: about 470 thousand tokens for the reviewers and 88 thousand for the supervisor, a third above the 420 thousand estimated, because the reviewers read benches and searched callers.

Fix: the approval gate's second alias lookup ignores `git -C`, so a push alias defined in another repository passes (`approved.py`, bash(), the `elif sub not in BUILTIN` branch).

Simplify: `problems()` reads `core.md` twice and builds the catalog twice; the `-C` directory join is written three times in `approved.py`; `analyse()` in `git_calls.py` has parameters no caller passes (check the body first); `lessons()` repeats `md_files()` (check symlink and order first).

Remove: `memory repeats`, `memory retro`, `kind_of` and `human()` have no caller outside the bench. The memory graph (`Graph`, `build`, `index`, `.memory/graph.db`) is read only by `memory find`, `show` and `stale`, which nothing outside the bench calls; removing it loses `stale`, the only check that flags notes citing changed rules, so it waits for the person.

Keep: the bounded reverse reader, the hand-written `gh` parser, `core.fsmonitor=false`, the force-flag list, `custodian_branch()`, and the untested GraphQL and `create_branch` checks (add bench lines instead); the cosmetic `memory.py` items.
