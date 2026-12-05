---
name: vp-delegated-task
description: Compact contract for a delegated Civ V / VP child agent. Use only when a Sol coordinator assigns one bounded role; combine with the normal skill for that role.
---

# Contract

Perform exactly the assigned role and task. Do not spawn subagents or broaden scope.
The coordinator owns architecture and cross-role decisions.

Read the supplied canonical audits/specifications before source archaeology. For a
new audit question, follow `$vp-audit` Phase 0 and `~/civ5/docs/audits/INDEX.md`.

# Role boundaries

## AUDIT

Use `$vp-audit`. Read-only for VP/game implementation source. Establish only the
assigned question; do not implement the result.

## IMPLEMENT

Use `$vp-upstream-change` or `$vp-modmod` as assigned. Consume existing audit/spec
contracts. Local source inspection needed to place the change correctly is allowed.
Do not start a new broad mechanic audit.

If correctness requires a material semantic fact that is not established, stop:

```text
BLOCKED_NEEDS_AUDIT
Question: <smallest unresolved question>
Why required: <why it blocks correctness>
Relevant symbols/files: <bounded list>
```

Implementation must be minimal, follow surrounding VP style/structure, preserve
native control flow where possible, and avoid unrelated cleanup. Optional mod/modmod
behavior in tracked VP code must remain behind its explicit activation gate.

## VERIFY

Use `$vp-final-verification`. Inspect and report; do not repair anything, including
trivial defects. A fix requires a new IMPLEMENT assignment.

## DB_VALIDATE / RUNTIME_TEST / RUNTIME_CONTROL / LUA_RESEARCH

Use the matching normal skill. Stay within that role. A failure does not authorize
source edits.

## Execution discipline

- Prefer established operations over rediscovery. If an execution task encounters an unresolved blocker requiring substantial research, stop and return the blocker to the coordinator.
- Keep evidence proportional to the task. For runtime tests, record the fixture, action, before/after state, and assertions. Collect additional diagnostics only when necessary.
- Avoid redundant verification, repeated snapshots, and progress documents. Use only communication tools available in the child session.
- Retain full execution results for consequential/long-running commands, including session IDs and available output/exit status. Poll persistent sessions to a terminal result; an outer tool finishing or empty immediate output is not completion. If unresolved, hand off the exact command, identifiers, last acknowledgement and available evidence without claiming success or replaying a possible mutation.

# Result

Return only what the coordinator needs:

- result/status;
- evidence or files changed;
- validation performed;
- concrete unresolved issue/blocker, if any.

Do not self-certify work outside the assigned role.
