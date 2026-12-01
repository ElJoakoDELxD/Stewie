# Chat cse_017LRgRV3k6jW45L7yXMQHDJ

Agent: custodian. Started 15-11-2026. This file name carries the platform id against `decisions/chat-label.md`; renaming it, also in history, is the cleaning tool's first job (`open/phase-plan-2026-12.md`, phase A).

## State (2026-12-01)
- PRs 3 to 7 merged into `candidate/2.0.0` (tip `5e3ef1a`); no `main`, no tags. Night agents ran 2026-11-18 (Haiku, read-only), then were disabled; a supervisor-tier review verified the auditor's findings (four confirmed, one refuted, two partly).
- The person created three GitHub rulesets (`decisions/github-rulesets.md`). The approval design "command, button, yes" was tested live and works (`decisions/approval-design.md`); the temporary test change to `.claude/hooks/lib/approved.py` is reverted and matches the committed file.
- Two stress tests of the local guards: `references/stress-tests-2026-12-01.md`.
- Eleven working principles agreed: `decisions/working-principles.md`. Version 1.0.0: `decisions/version-1.0.0.md`.

## Next
- Start phase A of `open/phase-plan-2026-12.md` after the person's `/clear`, on a new branch from `origin/candidate/2.0.0` (the local checkout still sits on the merged `fix/batch-1`). First: refuse guarded acts from subagents, then guards run from the published version, with benches. Each change lands by pull request: the main line now requires one.

## Open
- Accept edits and desktop surfaces for the approval button: to measure.
- Push of this memory: waits on the person's approval (leak-check first).

## Files
- Memory only: `memory/decisions/{github-rulesets,version-1.0.0,approval-design,working-principles}.md`, `memory/references/stress-tests-2026-12-01.md`, `memory/open/phase-plan-2026-12.md`; `open/first-release.md` and `open/release-items-program.md` closed into the plan.

## Dead ends
- A worker-tier model declined to write evasion spellings; the custodian wrote them as text for an offline harness.
- Restoring the guard file needed the file-editing tool, not a shell command.

## Improvements
- To the system, in phase A: the subagent refusal, guards run from the published version, the passing spellings as bench cases, the cleaning tool. Files: `.claude/hooks/lib/approved.py`, `.claude/hooks/guard-main.sh`, `tests/`, a new skill.
