---
title: A guarded act passes only by command, button, yes, the same in every mode
status: current
date: 2026-12-01
by: person
source: this chat; live test on 2026-12-01 with a temporary sentinel in .claude/hooks/lib/approved.py, since reverted
---
The person designed it: the agent cannot skip an approval because the approval is a gate on the act, not a step the agent chooses. For every guarded act: the agent asks in plain words; the person types `/principal-approves`; the hook, which fires on the act whatever the mode, checks that and returns `permissionDecision: "ask"`; the person presses the platform's button. Missing either, the act does not pass.

Measured live in auto mode on claude.ai (mobile web): no approval, refused before any button; approval and Deny, refused ("Denied by user"); approval and Allow, passed; the hook input carries `permission_mode`; a hook-forced button offers only "allow once", never "always" or "for this chat"; the button shows the command text, so the command itself must say in plain words what is approved. That mobile surface offers only the modes Auto, Accept edits and Plan, so refusing in auto would make approvals impossible; docs (hooks page, read through a summary) say a hook "ask" in auto goes to the person, not the classifier. Accept edits stays refused until measured.

Gaps found, to fix in phase A: a subagent spent the person's approval (the hook accepted it; the button held), so guarded acts must be refused when the hook input names a subagent (`agent_id`); the agent can edit its own guards, so guards should run from the published version, not the working copy. Not measured: desktop and terminal surfaces. The base under all of it is the GitHub rulesets (`decisions/github-rulesets.md`).
