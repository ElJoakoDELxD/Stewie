---
title: A guarded act takes its values from a tool, never typed
status: current
date: 2026-12-02
trigger: bash pulls/\d+/merge
trigger: bash \bgit\b.*\bpush\b.*\b(?:custodian|candidate/)
example: bash gh api -X PUT repos/o/r/pulls/9/merge -f merge_method=squash
example: bash git -C .agent push origin custodian
kind: reminder
about: CLAUDE.md "Verify before assert"
---
# A guarded act takes its values from a tool, never typed

A merge was sent with a commit hash spliced by hand from a short hash and a cut of the full one; GitHub refused it, and the person's one approval was spent on nothing. Before the call, check what it will send; in it, take every hash, number and branch from a tool's output (`$(git rev-parse HEAD)`, the pull request's own `head.sha`), never from memory or by editing a value.
