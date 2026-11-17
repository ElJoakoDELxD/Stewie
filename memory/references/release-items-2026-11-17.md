---
title: Status of the 2.0.0 release-review items and the prompt audit, from six read-only checks
status: current
date: 2026-11-17
source: issues 1 and 2 of the canon repository; tree of candidate/2.0.0 after pull request 6; branch notes/2.0.0-review at 607faa1
---
Findings from six worker checks (the lowest tier), each reported by file and line; items marked (verified) were also checked by the custodian. Item numbers are the release-review issue's own; A1 to A9 are the prompt-audit issue's. The person said none of these issues were written by them: an earlier custodian chat wrote them, and they want every item done.

Where lost work lives: no branch holds code for the open items. `notes/2.0.0-review` (file `decisions-2.0.0.md`) holds the approved designs as text. `fix/2.0.0-review` is stale (no merge base, built on the old memory format; do not merge). `feat/session-economy`, `feat/delegation-model` are already in the candidate. `feat/memory-graph` holds a few CLAUDE.md rules (one proposal per reply with its cost; a refused host stays refused; the session-link rule, since dropped on purpose) and the lessons mechanism; `deps/egm` vendors a plugin; `review/product-1` is a README review not applied.

Done (verified): 1 identity cannot be forged (bench in `tests/test-identity.sh`); 11 `attach custodian` needs the person; 16 principal-approves (except "bootstrap" as a guarded act); 9 checkout pinned; 20 version check only into main; 5 (the release workflow now runs only after CI, whose step compares the binaries); 17 in a different way (attach checks the kit against the committed template); 14 header by hook; 18 counts knowledge (memory/_example is excluded on purpose); A6.
Partial: 12 (git runs outside the sandbox; the git-runs-alone lesson exists), 7 (curl in `tools/bin/clock` is a cross-check but no document says so), 22 (continuity only at save, no session-start fetch), 13 and 21 and 23 and 24 (pieces exist, no verifier hooks), 25 (public memory rules partly), A3, A7.
Not done: 3 (autoAllowBashIfSandboxed still true, policy not in the tracked settings, no "Safe by default" in the README), 4 (activate.sh uses `ln -sf`, no cloud gate), 6 (STEWIE_DURABLE_HOME and `~/.stewie-durable` still switch the guard off), 15 (no `stewie_environment`), 8 (CONTRIBUTING not split), 10 (CHANGELOG lacks the onboarding-test sentence), A1, A2, A4, A5, A8, A9. 1b: decided against a hook, the sandbox protects the transcript; confirm with the person. 19: the template flag was measured true on 2026-11-16, not re-read (API rate limit).

Order of work, each batch its own pull request with a supervisor-tier merge review: (1) text and documents: A1 to A5, A7 to A9, 8, 10, 7, the CHANGELOG fold; (2) sandbox and security: 12, 3, 15, 4, 6, 17 denyWrite, 16 bootstrap, 22, each measured in a fresh session first; (3) learning and cost: 13, 21, 23, 14, 25 with the forget skill. Batch 2 changes behaviour for every copy and needs the person to measure in a real session.
