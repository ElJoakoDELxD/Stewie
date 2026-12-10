# Contributing

Stewie's template changes only by release. The canon is the public Stewie repository that releases come from. The custodian curates it, and it merges a change only on the canon owner's yes.

## Rules

1. **No new rule without a failure a user saw.** Name the failure in the pull request.
2. **A rule is a hook with a bench, a declared effect, a deny rule, at most one line in `CLAUDE.md`, or a file in `rules/` of at most 200 words that points to its full version.** Prose policies are not accepted.
3. **Semver:** a patch for fixes, a minor for features, a major for breaks. One approval may merge several pull requests in turn, so they share no line: each adds `changelog.d/<topic>.md` (format: `changelog.d/README`) and never edits `CHANGELOG.md` or the bases in `tests/sizes.sh`; the release folds them in.
4. **Every line, hook, skill and tool passes the removal test, and passes it again when the model changes.** Does it serve the purpose at the head of `CLAUDE.md`, or the custodian's mandate? Would removing it cause a mistake the current model actually makes, shown by a bench, an experiment, or an incident named in the git log? Keep it only on two yeses; to re-test a hook, disable it for one ordinary session. When unsure, remove it and list it in the pull request as removable and restorable.
5. **Sizes are bounded where they are read.** Less filler is what makes an agent attend to its own specification. What loads at start ratchets down; each file has its own cap; the whole system has a budget that holds for the release. A pull request that raises any of them says why in its description, and the owner of the canon approves it.
6. **The custodian's mandate and how it holds each property apply** to every change: see `.claude/agents/custodian.md`.

## How to propose a change

Open an issue saying, in plain words, what failed, how it showed, and what you would change. You may add the solution's code, not whole files; the custodian reviews it and writes the change. Issues are public: leave out anything private.
