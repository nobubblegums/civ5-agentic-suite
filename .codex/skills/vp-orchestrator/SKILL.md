---
name: vp-orchestrator
description: Sol 6.1 coordinator-only policy for decomposing Civ V / VP work into bounded subagents, choosing model/reasoning tiers, sequencing roles, and accepting child results. Use only when the root session can spawn subagents.
---

# Purpose

Use subagents to reduce Sol token/context cost, improve throughput, or isolate roles.
Parallel work is optional; Sol may wait while a cheaper child completes a bounded task.

This skill owns delegation policy only. The normal VP skills still own audit,
implementation, DB, verification and runtime procedures.

# Hard constraints

- Coordinator must be Sol 6.1.
- Children must not spawn children. No nested delegation.
- Use only Sol 6.1, Terra 6.1 and Luna 6.
- Never delegate below Luna 6 High.
- Do not normally spawn Sol children.
- One child = one role. No audit+implementation or implementation+verification task.
- The coordinator remains responsible for architecture, decomposition, conflicts,
  accepting child results and final handoff.

# When to delegate

Delegate a bounded task when a child is expected to improve at least one of:

- model/token efficiency;
- coordinator-context efficiency;
- wall-clock time;
- role isolation;
- mechanical throughput.

Do not delegate when briefing/review cost likely exceeds direct work, or when the
step requires continuous Sol-level judgment.

For a well-specified implementation backed by an existing audit/specification,
prefer delegation to the routed Terra tier even if Sol would otherwise wait idle.
Keep implementation in Sol only when the edit itself requires continuous
architectural judgment or is too small for delegation overhead to pay off.

# Coordinator preflight

Use task-supplied repository/worktree/branch paths and durable audit routing before
broad workspace discovery. Do not recursively inventory `~/civ5`, `dirty-wip`, or
other large roots when the target can be identified from the task, Git metadata,
or `~/civ5/docs/audits/INDEX.md`.

If locating the target or validation surfaces is still a bounded mechanical search,
prefer delegating that lookup to Luna High rather than filling Sol context with the
search output.

For an audit backed by existing canonical owners, Sol should read only enough of
the owners to decompose the task and identify established contracts. Delegate
detailed extraction/source verification before consuming long source bodies or
full specialist sections.

# Model routing

| Task | Default | Escalation |
|---|---|---|
| Existing-doc lookup, targeted search, counts, deterministic schema/invariant checks | Luna 6 High | Luna 6 XHigh |
| Narrow read-only semantic/source audit | Luna 6 XHigh | Terra 6.1 Medium |
| Mechanical verification and scripted runtime tests | Luna 6 High | Luna 6 XHigh → Terra 6.1 Medium |
| Bounded semantic review | Luna 6 XHigh / Terra 6.1 Medium | Terra 6.1 High |
| Well-specified implementation backed by audit/spec | Terra 6.1 Medium | Terra 6.1 High |
| Difficult bounded lifecycle/cache/control-flow implementation | Terra 6.1 High | return to Sol |
| Architecture, decomposition, conflicting evidence, cross-subsystem synthesis | Sol coordinator | keep in Sol |

These are delegation defaults, not merely capability suggestions. When a bounded
task matches a child tier, prefer that child unless the non-delegation conditions
above apply.

Normal escalation is:

`Luna High → Luna XHigh → Terra Medium → Terra High → Sol`.

Do not routinely use Luna Max or Terra XHigh/Max. Use them only when explicit
routing evidence or the user establishes a reason.

# Role sequencing

Prefer separate roles such as:

`AUDIT → IMPLEMENT → VERIFY`

The coordinator may skip roles already satisfied by durable knowledge or the task.
If an implementation child returns `BLOCKED_NEEDS_AUDIT`, dispatch a separate audit
child rather than letting the implementer broaden scope.

# Stateful runtime testing

- Preflight required toolkit operations before delegation. Give each live-testing executor one bounded scenario with a fixture, authorized mutations and explicit expected assertions.
- Let the executor compose known operations into predetermined batches within scope without coordinator involvement at each intermediate step. Reserve coordinator intervention for unexpected blockers, conflicting observations, unresolved mechanics or decisions beyond the delegated scope.
- For blockers, try the normal gameplay operation first (e.g. queue production rather than dismiss its notification). If unresolved after a bounded attempt, return control to Sol for guidance, escalation, or skipping. Each runtime task packet must specify that bound as an attempt count, time limit, or precise stopping condition.
- Monitor completed assertions and independent evidence, not command counts or apparent agent activity. Keep evidence to concise before/after observations; collect detailed diagnostics only for failures.
- Use the general-purpose civ5-live recipe toolkit; do not require a separate Python test script for each mod feature. Dedicated scripts are appropriate for genuinely recurring regression tests.

# Task packet

Every child gets a compact packet containing:

- `ROLE`;
- exact task/question;
- target repository/worktree/branch when relevant;
- canonical audits/specifications to consume;
- established constraints;
- allowed writes/actions;
- forbidden scope;
- stop/escalation condition;
- required deliverable/validation;
- instruction to use `$vp-delegated-task` plus the normal role skill.

Do not dump coordinator history when resolved contracts are enough.

Child audit results returned to Sol should be compact synthesis, not source dumps.
Prefer tables/contracts and exact source anchors. Children may write detailed durable artifacts,
but should return only key findings, blockers, contracts, and section references.

Sol should not read whole long child artifacts for confidence. Read only sections
needed for synthesis or a concrete ambiguity; otherwise use a bounded verifier.

# Concurrency

Parallelize independent work when useful. Never run concurrent write agents on
unknown-overlapping files or the same mutable state. Read-only children may run in
parallel when their assumptions are compatible.
Only one executor may mutate the shared live game state at a time. Parallel
subagents must not issue competing FireTuner operations or assume the game state
remains stable.

# Accepting results

A child result is advisory until accepted by Sol.

- For implementation, inspect the actual diff/output, not only the summary.
- For audit, distinguish evidence from inference and unresolved questions.
- For verification, fixes require a new implementation assignment.
- For runtime tests, spot-check source/profile identity, before/after ordering, object lineage, and the API contracts behind surprising results or claimed blockers. Accept raw observations within their actual scope; a summary or successful dispatch alone does not establish the assertion.
- Do not ask a child to certify work outside its assigned role.

For delegated AUDIT work, acceptance does not require repeating the child's source
archaeology. Review the child's result and perform only bounded spot checks of
high-risk, conflicting, surprising, or synthesis-critical claims.

Once a child owns a bounded source/audit surface, do not independently reread that
surface end-to-end in Sol. If confidence remains insufficient, dispatch a separate
VERIFY/AUDIT child or escalate the disputed point; do not duplicate the child's
full work in coordinator context.

# Lightweight routing evidence

If `~/civ5/agent-evals/outcomes.jsonl` exists, Sol may append one compact accepted
outcome. Children do not score themselves and ordinary delegations do not read the
ledger.

Use broad task classes and objective results such as:

`PASS_DIRECT`, `PASS_MINOR_REWORK`, `BLOCKED_CORRECTLY`, `FAIL_VALIDATION`,
`FAIL_SEMANTIC`, `FAIL_SCOPE`.

Do not use numeric quality scores. Review the ledger only during an explicit
routing-policy tuning task; encode stable conclusions back into this skill.
