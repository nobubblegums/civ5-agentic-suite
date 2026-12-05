---
name: civ5-lua-research
description: Escalate unresolved Civ V or Vox Populi Lua/UI operations after live queries and the active context's Lua/XML cannot establish a safe operation; verify and preserve one reusable recipe, or maintain civ5-live operator contracts and validation.
---

# Research escalation for an unresolved runtime operation

For operator/catalog maintenance, go to the maintenance section below and inspect
only the relevant code/catalog. For unresolved runtime research, check the relevant
entry in `~/civ5/projects/civ5-live/recipes.json` first. If the operation is already solved, return to `$vp-live-test` or
`$civ5-runtime-control` and use it. Do not re-audit known operations.

Missing runtime knowledge does not automatically mean starting at bindings or
C++. During live operation, begin with narrow runtime introspection, the exact
active UI Lua/XML (`context-info NAME`), then current shipped/VP Lua usage.
Finish a safe one-off operation with independent verification when possible;
record the gap and harden afterward. Do not interrupt an active test for broad
archaeology, documentation or recipe work unless execution is blocked or the
observed behavior conflicts with its contract.

Escalate here when no safe verified runtime/UI route exists, a genuinely new
Lua API is required, arguments/returns or relevant side effects remain unclear,
observations contradict a helper/recipe contract, a crash/native defect needs
investigation, or the underlying mechanic is being implemented/changed.
Explicit research/hardening requests also belong here.

The task-selected repository/branch/baseline is authoritative; it need not appear
in [source-map.md](../../references/civ5/source-map.md). That map constrains searches
into shared/reference/runtime-profile roots; [lookup.md](../../references/civ5/lookup.md)
provides targeted searches. Its pinned civ5-live VP 5.4.8 profile is not a universal
implementation target. Search the selected source and relevant approved shared
roots, never unrelated workspace repositories recursively.

1. Classify ownership: current VP DLL/gameplay, Firaxis executable/frontend,
   Lua/UI-local, or unresolved. Keep the operational question small.
2. For unknown runtime/UI operations, use the narrowest runtime query → exact
   active context Lua/XML → current shipped/VP Lua usage before escalating to
   a Lua binding and underlying C++. A missing recipe alone does not require
   a C++ trace. Use static DB/GameInfo facts as candidates, not proof of current
   legality. Preserve full Type names and actual runtime IDs.
3. For a previously unverified Lua API, inspect current binding/registration
   and establish its argument/return contract before introducing it. Trace
   C++ when higher-level evidence cannot settle material semantics/side effects,
   conflicts, dangerous operations or engine defects. For executable-owned APIs
   whose implementation is unavailable, shipped usage plus live verification can
   establish the practical contract. Implementation work retains rigorous
   current-source/call-path/configuration verification; runtime shortcuts do not
   weaken that standard. Use `$vp-audit` for broader mechanic research.
4. Historical guide, prebuilt DBs and external automation repos are discovery
   aids under their source-map authority limits. Use `$vp-db-validation` for
   effective data or provenance; never assume the snapshot matches the selected VP version.
5. Probe the smallest harmless form in the correct current FireTuner state
   through the relay. Enumerate names/IDs and resolve duplicates; do not guess
   state IDs, APIs or callbacks. Mutations must fit the user's authorized task;
   otherwise complete source work and preserve a provisional recipe.
6. Add/update the smallest `civ5-live/lua/*.lua` template and `recipes.json` entry,
   or a reference-only recipe when execution is unresolved. Record context,
   exact source paths/symbols, mechanism, parameters, prerequisites, success
   observation, async waits, failure conditions and applicable VP version.
   Add meaningful helper tests when new orchestration needs them. Apply the
   maintenance checks below; ordinary callers need not run them.

## civ5-live maintenance

Extend the existing runner with small templates; do not import another automation
framework or inject a large persistent Lua runtime.

For changes to recipes, operator code/contracts or maintenance/operator docs,
run the relevant unit-test suite **and** `validate.py`; the full suite is the
normal choice when shared contracts or coverage are uncertain:

```bash
python3 -m unittest discover -s "$HOME/civ5/projects/civ5-live/tests" -v
python3 "$HOME/civ5/projects/civ5-live/validate.py"
```

Tests use mocks; the validator checks catalog/source/links/routing and reports
Lua 5.1 syntax checks separately when the compiler exists. Neither proves real
game behavior. Preserve per-recipe/branch runtime status until an actual live
run verifies it. Discover implementation details from catalog/code; consult
`helper-sources.json` / `THIRD_PARTY_NOTICES.md` when adapting external code.

Use public evidence labels from `~/.codex/AGENTS.md`. In catalog metadata,
`SOURCE_VERIFIED`, `SHIPPED_LUA_VERIFIED`, `REFERENCE_ONLY`, `INFERRED` and
`RUNTIME_TESTED` retain their narrower provenance meanings. Preserve the actual
tested release and observed values; source verification of 5.4.8 cannot upgrade an older runtime
report to 5.4.8. Where no implementation is available, say precisely which
small live check remains. Avoid broad source summaries and operation-specific
new skills. Once established, the recipe should let the next session act
without repeating this research.

An interrupted native run is not a failed Lua API proof. Preserve exact
crash/log/dump evidence and separate severe memory pressure from established
causation. Keep an interrupted context-teardown candidate out of automatic
execution until an isolated verification actually completes.

At task completion, use `$civ5-knowledge-capture` only for a newly resolved
reusable contract still missing from durable knowledge. Directly recording the
contract in its owner leaves no duplicate capture work.
