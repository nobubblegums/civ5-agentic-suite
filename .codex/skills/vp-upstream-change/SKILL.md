---
name: vp-upstream-change
description: Implement bugfixes, improvements, or feature/proposal integrations intended to live directly in the Vox Populi repository and be suitable for upstream review. Use when changes should modify tracked VP DLL/database/Lua/UI/localization files rather than be delivered as a standalone modmod.
---

# Purpose

Make the smallest coherent VP-integrated change suitable for upstream review.

Everything implemented under this workflow should belong to the repository itself.

Do not use modmod packaging or VFS overrides merely to avoid modifying VP source.

# Delegated implementation

When used under `$vp-delegated-task` as `IMPLEMENT`, consume the supplied audit/spec.
If a material semantic fact is missing, return `BLOCKED_NEEDS_AUDIT` to the Sol
coordinator instead of broadening into a new mechanic audit.

# Before implementing

Establish which VP repository and branch the task targets. Follow `~/.codex/AGENTS.md`:
ordinary VP implementation must not be performed directly on `main` or `master`.
Use the baseline/version specified by the task or applicable tooling/profile when a clean
comparison is needed. Do not modify a clean baseline as implementation source.

## 1. Establish current behavior

If the task follows an audit, reuse its verified findings.

Otherwise perform the minimum targeted source audit necessary to locate:

- the authoritative calculation/application path;
- current database/configuration;
- human and AI surfaces;
- feature gating;
- relevant caches/persistence;
- UI/Lua surfaces where applicable.

For unfamiliar mechanics, use `$vp-audit` first rather than guessing.

## 2. Find the closest current VP analogue

Prefer an existing current repository pattern over historical guide examples.

For DB-backed DLL features, inspect the full lifecycle as applicable:

```text
schema/data
→ Cv*Entry loading
→ processing/cache
→ gameplay logic
→ AI evaluation
→ Lua/UI exposure
→ serialization/sync
```

Not every task needs every stage.

## 3. Determine the correct tracked write surfaces

Changes may legitimately touch:

- `(1) Community Patch`;
- `(2) Vox Populi`;
- DLL source;
- Lua/UI;
- localization;
- manifests/project files;
- other tracked VP components.

Follow the current repository structure and load order. For packaged content,
inspect the actual `.modinfo` and current examples: files, imports/VFS, DB actions,
entry points, dependencies and any required hashes/generated metadata. Override
precedence depends on package/load order, including separate UI variants.

Do not create a local modmod folder for an upstream-integrated change.

# Database/content changes

When changing existing VP balance/data:

- modify the appropriate current VP SQL/XML source;
- prefer the existing file/statement that owns the same object or mechanic;
- inspect load order and later overrides;
- avoid duplicate UPDATEs when the current organization expects consolidation;
- validate effective results with `$vp-db-validation` when practical.

When adding schema or a DB-backed DLL ability:

- identify the creating package, activation/load order and shared schema owner;
- add `Cv*Entry` storage/getters/loading where needed;
- implement runtime behavior;
- consider processing/cache lifecycle;
- teach relevant AI valuation if the ability affects decisions;
- preserve safe defaults.

Do not hardcode balance values in DLL code when current VP architecture expects data/Defines.

# DLL changes

Use the actual Civ V DLL toolchain's compiler-compatible idioms, not modern
syntax by assumption. Do not modernize unrelated code. Check conversions,
overflow, vector bounds, static initialization and deterministic arithmetic;
integer yields, yield ×100, floating point, rounding, percentiles and smoothing
are distinct. Reordering arithmetic requires checking rounding effects.

Check:

- gating;
- nullability/sentinels;
- deterministic behavior;
- serialization/sync;
- cache invalidation;
- hypothetical callers;
- AI callers;
- multiplayer implications.

Inspect the nearest runtime `MOD_*`/database gating pattern; do not mistake it
for compile-time exclusion. Preserve the disabled path where required.

For a new cached `CustomModOptions` switch, verify its DB row, `MOD_OPT_DECL`,
matching `MOD_OPT_CACHE` assignment in `CustomMods::getOption` initialization,
and public `MOD_*` macro/accessor. The option-loading log reports the map value,
not proof that the cached bit was assigned. Use the canonical database-loading
contract routed through `~/civ5/docs/audits/INDEX.md`.

For persistent members/enums, check enum ordering, constructor initialization,
reset/uninit, archive order and network synchronization separately. Preserve same-build save
consistency even when migration is out of scope; add migration/version machinery
only when required. If a shared human action changes synchronized state, verify
the network/application path.

For caches, trace population, invalidation, force-recalculation callers and
city/global refresh differences. Diagnostics/logging must observe state without
forcing refreshes or changing gameplay merely to make values agree.

# AI

Do not assume gameplay support automatically means AI support.

Distinguish candidate generation, eligibility, scoring, exact/cached calculation,
selection and application. Match the existing AI approximation level: hypothetical
evaluation need not fully simulate future game state. Do not redesign unrelated
scoring. Separate mathematical invariants, balance expectations and statistical
behavior when assessing coupled calculations.

If the change does not require AI modification, state why.

# Lua/UI

Never invent an API; C++ existence does not prove Lua exposure. For a new or
changed Lua call/binding, verify the current `CvLua*` registration, arguments,
returns and relevant side effects, following the nearest binding pattern. Recheck
when semantics are unclear or observations conflict; known runtime-tested calls
do not require repeated binding archaeology merely to execute them.

Identify actual EUI/non-EUI variants and VFS precedence; use localization keys.
UI display is not gameplay-calculation authority. Frequent getters must not mutate
gameplay or emit high-volume logs.

Avoid whole-file VFS-style overrides when the change is integrated directly into VP and a tracked source edit is appropriate.

# Scope discipline

Do not:

- fold unrelated bugs into the feature;
- refactor nearby systems for elegance;
- add speculative compatibility layers;
- preserve obsolete behavior unless required;
- create generic infrastructure without a demonstrated need.

If a generic bug is discovered, isolate it when practical.

## Diagnostic/logging implementations

Source auditing may trace upstream dependencies exhaustively while runtime
instrumentation remains local to the decision/event being explained. These limits
apply to implementation scope, not source knowledge.

- Mirror the nearest current VP logging pattern before inventing a new one;
  prefer a nearby gated write of an already-computed native value.
- Logging should normally be owned by the decision/event being explained. Consume
  outputs from upstream managers rather than instrumenting their histories unless
  that history is explicitly the requested subject.
- Do not introduce generic observer wrappers, generalized state epochs, global
  lifecycle tracing, manifest traversals or telemetry frameworks merely to make
  every audited dependency runtime-reconstructable.
- If a requested observation requires substantial generic infrastructure or
  unrelated-system instrumentation, leave it explicitly unobserved (for example NOT_OBSERVED in a coverage table) and report the limitation.
- Set an implementation budget for diagnostics: a new abstraction must demonstrate
  repeated need in existing VP-shaped code, not merely make instrumentation elegant.
- Compile and runtime-test the smallest useful trace as early as practical, when
  available, before expanding secondary coverage. Report unavailable checks under
  the existing validation rules.
- Synthetic/static completeness tests do not substitute for verifying that the
  emitted runtime artifact is small, readable and useful.

Prefer: existing computed value → local gate → structured write → original control flow continues.

Choose the schema and backend from the relevant current VP pattern; no universal
schema or backend is required.

# Validation

Use the cheapest relevant layers:

1. source/static checks;
2. targeted scripts/invariants;
3. `$vp-db-validation` for SQL/XML/localization;
4. manifest/project checks;
5. DLL compilation when available;
6. narrow runtime testing when available.

Always use `$vp-final-verification` before handoff.

# Git expectations

The final implementation should be represented by tracked repository changes only.

Do not commit unless explicitly asked.

Do not stage `.codex/` material.

Do not include local modmod directories.

Use normal Git commands for pushes. If connectivity fails, troubleshoot briefly, then stop and ask the user before attempting alternative methods (e.g. GitHub API commit reconstruction). Never reset or replace commits as a workaround without explicit approval.

# Deliverable

Report:

- what changed;
- why this is the appropriate current VP integration point;
- DB/DLL/UI/AI lifecycle decisions;
- validation performed;
- compile/runtime testing not performed;
- any separate issue discovered but intentionally left out.
