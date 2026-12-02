---
title: A failure found is fixed at its cause, not logged
status: current
date: 2026-12-02
trigger: reply (?i)\b(?:l[ao]s? (?:anoté|registré|dejé anotad[ao]s?)|(?:logged|noted|recorded) (?:it|this|them))\b[^.]{0,50}?\b(?:como|as) (?:un |una |a )?(?:fallos?|fallas?|errore?s?|failures?|miss(?:es)?|evidencia|evidence)\b
example: reply Lo anoté como fallo del revisor.
kind: error
about: decisions/working-principles.md step 8
---
# A failure found is fixed at its cause, not logged

Twice on 2026-12-02 a failure was written down as evidence instead of fixed: the gatekeeper's repeated false block, parked for a later phase, and the learning reviewer's missed correction, logged in the trial table. Logging is not fixing. When a failure is found, name its cause and change the cause in the same reply (the prompt, the pipeline, the rule); the log records the fix, not the failure alone. A third time escalates this lesson to a block.
