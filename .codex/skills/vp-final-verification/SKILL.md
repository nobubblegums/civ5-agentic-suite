---
name: vp-final-verification
description: Perform final whole-result verification for a Vox Populi implementation before handoff. Use after upstream VP changes or modmod work to inspect the complete diff/output, check Git hygiene, run relevant static/DB/manifest checks, classify what was actually validated, and identify remaining compile/runtime uncertainty.
---

# Purpose

Verify the implementation that actually exists on disk, not the implementation remembered from the conversation.

This skill is a final gate, not a redesign pass.

Do not introduce unrelated cleanup while verifying.

# Delegated verification

When used under `$vp-delegated-task` as `VERIFY`, the implementation is read-only:
report findings and do not repair them. Corrections require a separate implementation
assignment from the Sol coordinator.

# 1. Establish repository state

Run:

```bash
git status --short
git diff --stat
git diff --check
```

Inspect the complete relevant diff.

If comparison to clean VP base matters, use the known clean baseline/branch specified by the task or root guidance.

Do not assume all relevant files appear in `git diff`: local modmod files may intentionally be untracked.

# 2. Classify outputs

Separate:

## Tracked VP changes
Files intended to live in the repository.

## Local modmod files
Untracked local package/content that must not be committed under the user's current workflow.

## Local tooling/reference files
`.codex` or scratch/report artifacts that must not be staged.

Flag accidental crossover.

# 3. Check scope

Ask:

- Did any unrelated tracked file change?
- Did a refactor expand beyond the requested mechanic?
- Were generated/review/export files accidentally staged?
- Did modmod files become tracked?
- Did tracked VP balance content accidentally absorb mod-specific data?
- Did an upstream task accidentally create VFS/modmod workaround files?

If delegated as `VERIFY`, report unexpected scope without fixing it. Otherwise report unexpected scope before fixing it unless the correction is trivial and clearly within the task.

# 4. Run applicable validation

Use only relevant layers.

## Source/static
Examples:

- `git diff --check`;
- targeted grep/invariant scripts;
- syntax/structural inspection;
- enum/sentinel/rounding checks.

## Database/localization
Use `$vp-db-validation`.

## Mod manifests / VFS
Check:

- files/actions/import settings;
- dependencies;
- entry points;
- expected override paths;
- non-EUI/EUI coverage where relevant.

## DLL
Compile only if the actual Civ V/VP toolchain is available.

Do not equate generic compiler/static parsing with a valid VP DLL build.

## Runtime
Use `$vp-live-test` for gameplay checks and `$civ5-runtime-control` for lifecycle/
frontend work through the existing relay. Confirm that the loaded runtime matches
the task-selected implementation/baseline; the pinned civ5-live profile in
[source-map.md](../../references/civ5/source-map.md) is not authority for unrelated
tasks. Mocked helpers and older reports do not certify a new VP release.

If game runtime is unavailable, provide a focused manual test matrix instead of claiming success.

# 5. Regression review

Verify the implementation preserves explicitly out-of-scope behavior.

Check important neighboring paths identified during the task, such as:

- feature disabled path;
- human vs AI;
- manual vs automatic action;
- existing legacy API;
- trade/network path;
- cache invalidation;
- save/load;
- EUI/non-EUI.

Do not mechanically test every category if irrelevant.

# 6. Validation labels

Use the public evidence vocabulary in `~/.codex/AGENTS.md`:
`VERIFIED_IN_SOURCE`, `VERIFIED_IN_DB` and `RUNTIME_TESTED`, qualifying scope and
uncertainty. Identify AI/autoplay coverage under `RUNTIME_TESTED` explicitly.
Keep catalog-internal provenance labels in the catalog.

Additional check outcomes remain useful:

- `STATIC_VALIDATED` — targeted scripts/static checks passed; identify mocks.
- `MANIFEST_VALIDATED` — package/VFS/dependency structure checked.
- `COMPILED` — actual required VP DLL build completed successfully.
- `NOT_TESTED` — explicitly outstanding, including an unavailable Windows toolchain.

A check outcome does not prove another evidence level or broader behavior.

# 7. Minimality review

Compare the final diff to the task's actual goal.

Ask:

- Is every added abstraction necessary?
- Could the same requirement be met with less plumbing?
- Is old compatibility machinery required?
- Did optional QoL grow into a subsystem?
- Are there changes present only because an earlier design direction was abandoned?

Do not rewrite a working implementation solely to reduce line count. Flag material over-complexity with concrete evidence.

When diagnostic work uses source recovery to claim unchanged native tokens,
remove only explicitly identified diagnostic transformations. Preserve native
parentheses, single-statement braces and scalar `++`/`--` forms; broad
normalization can hide abandoned wrapper residue even when those forms appear
semantically equivalent. Negative controls should detect redundant grouping,
added braces, scalar-form changes and precedence-changing regrouping. Recovery
checks support static source/minimality claims, not DLL/runtime validation; still
inspect the complete diff. This does not require new recovery tooling for
ordinary changes that make no such claim.

# 8. Final report

Use a compact structure:

## Result
What the implementation now does.

## Tracked VP changes
Files and purpose.

## Local modmod
Files and Git status, if applicable.

## Validation
List labels and concrete checks.

## Regression/scope
Important preserved paths and any unexpected changes.

## Outstanding
Compile/runtime/AI/save-load tests not performed.

## Risks
Only concrete remaining risks.

# Hard rules

- Inspect the actual final state.
- Do not claim runtime validation without runtime execution.
- Do not commit unless explicitly requested.
- Do not stage local modmod or `.codex` files.
- Do not manufacture cleanup work when the implementation is already coherent.
