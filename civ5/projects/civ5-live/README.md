# Civ V live recipes

`civ5-live` lets you inspect and operate Civilization V from WSL through the
local authenticated Windows relay and its native FireTuner session. It uses
Python 3's standard library; no external automation framework is installed.

For gameplay and test planning, start with
[CIV5_LIVE_CAPABILITIES.md](CIV5_LIVE_CAPABILITIES.md). It describes available
operations, inputs, preconditions, independent observations, scenario setup and
limitations. The catalog and implementation define exact executable contracts.

## Getting started

With the existing relay configured and Civ V available:

```bash
LIVE="$HOME/civ5/projects/civ5-live/civ5_live.py"
python3 "$LIVE" health --compact
python3 "$LIVE" game status
python3 "$LIVE" run identity
python3 "$LIVE" run snapshot
```

Compact health distinguishes connection/session readiness from InGame availability;
full `health` and `states` provide diagnostics. An identity/snapshot read attaches
to the running game without a separate attach command. To start the currently
selected CP/VP game from a ready frontend:

```bash
python3 "$LIVE" start-modded --timeout 120
```

Startup follows the normal menu/Start/Begin route, checks selected and activated
CP/VP release metadata, and waits for unpaused InGame. It does not toggle mods or
rewrite setup. Launching a process alone does not establish gameplay readiness.

The client uses `VP_RELAY_TOKEN` or `~/.config/vp-test/token`, discovers the host
from WSL's default IPv4 route and connects on TCP 8765. It disables HTTP proxies
and redirects. Windows access is limited to the relay's fixed operations: no
arbitrary shell, file/path/PID input, direct tuner socket or alternate backend.

## Finding an operation

Known recipes run as `run NAME --param name=value`. `show NAME` describes inputs,
preconditions, semantics and evidence; `list` browses the catalog.
`context-info CityView` provides an offline index of paired Lua/XML and actions.
Runtime selection/visibility still determines the active UI.

```bash
python3 "$LIVE" run research.available
python3 "$LIVE" show research.choose
python3 "$LIVE" run research.choose --param tech=TECH_TYPE
python3 "$LIVE" run research.inspect
```

Replace `TECH_TYPE` with a currently legal full Type. The capability reference
includes explicit-city production, selected-unit founding, turn blockers, log
cursors, paged snapshots and controlled scenario fixtures. Normal gameplay routes
and direct instrumentation have different semantics even when both are tested.
Scenario setters bypass mechanics and cannot provide transactional rollback.

Use independent observations to verify mutations. An acknowledgement is not a
completed turn/transition, and uncertain writes are not automatically replayed.
Multi-request snapshots are not atomic and debug queries can expose hidden state.

## Running a predetermined batch

`batch PLAN.json` executes a nonempty JSON array in order using one `Runner`.
Each entry has a required `recipe` ID and optional `params` object; other fields
are rejected. For example, after inspecting `research.available` and selecting a
currently legal technology, save this as `plan.json` (replace `TECH_POTTERY` if needed):

```json
[
  {"recipe": "research.choose", "params": {"tech": "TECH_POTTERY"}},
  {"recipe": "research.inspect"}
]
```

```bash
python3 "$HOME/civ5/projects/civ5-live/civ5_live.py" batch plan.json
```

The whole plan is checked offline before connecting: structure, recipe IDs,
allowed parameters, static values, reference syntax/ordering and execution policy.
Rendered source budgets are checked for literals and known portions of dynamic
steps; resolved values and the complete source are checked before their step runs. Batch accepts
Lua observation recipes and mutations with an existing independent `Runner.run()`
postcondition check (`verify`, `scenario_verify` or `ui_verify`). Acknowledgement-only mutations
(including `turn.end`, city-screen actions and technology-popup dismissal), research-only
candidates, and workflow/HTTP/reference entries are rejected before any step runs.
Adding an observation after an acknowledgement-only action does not make it eligible.

Runtime legality, turn/ownership guards and UI contexts are checked when each step
runs. Existing verification waits may poll observations; batch never retries a
mutation, rolls back state, adds interruption actions or plans fixtures. Explicit
verified diplomacy responses are described in [routine interruptions](docs/ROUTINE-INTERRUPTIONS.md). There are
no expressions, string interpolation, conditionals, loops or arbitrary Lua inputs.

A whole parameter value may reference a completed earlier step's raw `Runner.run()`
result with exactly this JSON shape:

```json
{"$ref": {"step": 1, "path": ["action", "observe", "unit"]}}
```

`step` is **one-based**, matching report `index`. The path starts inside `result`,
not the report wrapper. String segments select exact object keys; nonnegative
integer segments select **zero-based array indices**, for example
`["items", 0, "id"]`. Paths must be nonempty arrays. Forward/self references,
fallbacks and extra reference fields are rejected; keys are literal, with no
dotted-path parsing. A string
containing `$ref` is ordinary literal text; reference objects cannot be nested
inside other parameter values, recursively evaluated or used as recipe IDs.

For an authorized disposable fixture, [examples/spawn-promote-inspect.json](examples/spawn-promote-inspect.json)
contains this complete dependent plan:

```json
[
  {"recipe": "scenario.unit.spawn",
   "params": {"player": 0, "type": "UNIT_WARRIOR", "x": 12, "y": 13}},
  {"recipe": "scenario.unit.promotion",
   "params": {"player": 0, "unit": {"$ref": {"step": 1, "path": ["action", "observe", "unit"]}},
              "promotion": "PROMOTION_SHOCK_1", "present": true}},
  {"recipe": "scenario.unit.inspect",
   "params": {"player": 0, "unit": {"$ref": {"step": 1, "path": ["action", "observe", "unit"]}},
              "promotions": true}}
]
```

Copy the file and adjust player/coordinates/unit Type/promotion to the inspected
game. The spawn recipe requires an empty compatible non-city plot, and the
promotion must already be present or currently acquirable. No fixture is planned
automatically. Then execute the prepared file:

```bash
python3 "$HOME/civ5/projects/civ5-live/civ5_live.py" batch /path/to/prepared-plan.json
```

Spawn must finish its existing independent verification before its assigned ID
can flow to promotion and inspection. Immediately before each dependent step,
references are resolved and checked against the target parameter's existing
type/range/choice/length rules, then passed to normal `Runner.run()`. Zero, false
and strings retain their types; no numeric/string coercion occurs. Null is allowed
only where the existing parameter contract permits it. Objects/arrays cannot be
passed to scalar parameters, and returned reference-shaped data is never evaluated.

Recipes have no declared result-field schemas, so preflight cannot prove that a
path exists or has the right type. Every static parameter is still checked before
any dispatch, even in later dynamic steps. Unresolved declarations are omitted
only from offline source-size checks, never replaced by guessed IDs or dispatched.
Actual paths/types and fully expanded source budgets are checked at execution;
failures stop before the affected step, preserving earlier changes/results.
`INVALID_BATCH_REFERENCE` identifies the parameter/reference and, when applicable,
the failed path offset or parameter-validation cause. Source-size errors retain
their existing code. No missing value causes a replay, fallback or rollback.

Authorization inputs `authorize_decline` and `disposable`, plus the diplomacy
`action` choice, must remain literal. A prior result cannot grant permission or
choose a diplomatic response. All existing research-only/unverified-mutation
restrictions remain in force.

Batch prints one JSON report to stdout and exits **0** for success or **1** for
failure. `completed` contains one-based `index`, `recipe`, supplied `params`, and
the unchanged runner `result` for each completed step. Dynamic steps additionally
record `resolved_params` while preserving original references in `params`; on
resolution failure, `resolved_params` may contain only the already validated
prefix of parameters. Literal-only reports retain their previous structure. `failed_step` identifies
the failed operation (or invalid input), while `error` preserves its code, message
and available details/observations; UI dispatch trace is included when available.
`phase` is `validation`, `connection` or `execution`. Success has null `failed_step`
and `error`; file/connection failures have no failed operation. Python callers can
use `Runner(relay).run_batch(plan)`; like `run()`, it assumes relay readiness.

A failed step may already have changed the game. Inspect the report and current
state before constructing another plan; do not replay the whole file. The sequence
is not atomic: turns, legality, ownership and modal UI can change between requests.
Success certifies only each recipe's existing checks, not a stable world state or
the larger test's gameplay hypothesis. Forced process termination may lose the report.

## Project structure

| Artifact | Contents |
|---|---|
| [civ5_live.py](civ5_live.py) | CLI, relay requests, orchestration and guarded verification |
| [recipes.json](recipes.json), `lua/` | Typed operation contracts, mechanisms, prerequisites and per-recipe evidence |
| [ui-contexts.json](ui-contexts.json) | Paired UI sources, controls/callbacks and semantic routes |
| [corpus.json](corpus.json) | Approved source roots; pinned VP 5.4.8 revision `7307aefdf985a4f401a7996a896283557b896e2b` |
| [helper-sources.json](helper-sources.json), [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) | Adapted snapshot provenance, exact revisions/hashes and retained license notices |
| `tests/`, [validate.py](validate.py) | Mock unit tests and static catalog/source/contract validation |
| `validation/` | Recorded check results, runtime observations and incident evidence |

Snapshot units, sparse-ID paging, cache behavior and scenario side effects are
described in the capability reference and individual recipes. Source roots and
research lookups live under `~/.codex/references/civ5/`; original reference DBs
and the historical guide remain under `~/.codex/vp_references/`.

## Evidence and current limits

Runtime status is per recipe, version and tested branch/UI variant.
`SOURCE_VERIFIED` / `SHIPPED_LUA_VERIFIED` are catalog source provenance, not live
proof (`VERIFIED_IN_SOURCE` in public reports). `RUNTIME_TESTED` means an actual
recorded game run; mocks and prior reports retain their narrower scope. Loaded
CP/VP Teasers identify the release; numeric mod versions or DLL GUID alone do
not identify it, and metadata does not hash the binary.

Return-to-menu remains research-only after an interrupted native crash, and save
loading is also blocked from normal dispatch. See
[MENU-AND-SAVES.md](docs/MENU-AND-SAVES.md) and
[crash-analysis.md](validation/crash-analysis.md). Neither a stable return nor
FireTuner causation was established. There is no generic action dispatcher,
full-world atomic export, debugger, DLL build/deployment or mod installer here.

## Development and validation

Keep changes to the smallest mechanism/catalog entry or operator behavior needed.
Use current code/catalog for implementation details and preserve recorded evidence
scope. Codex maintenance instructions belong to `$civ5-lua-research`; this README
is human-facing project documentation, not a required policy input.

Run the relevant unit tests and the validator after maintenance changes; the
complete suite is:

```bash
python3 -m unittest discover -s "$HOME/civ5/projects/civ5-live/tests" -v
python3 "$HOME/civ5/projects/civ5-live/validate.py"
```

Unit tests use mocks. The validator checks source paths/symbols, catalog coverage,
Lua templates, links, approved roots and installed skill routing. Lua 5.1 syntax
compilation is reported separately when a compiler is available. These checks
do not launch Civ V and do not replace real runtime testing. Actual observations
belong under `validation/` with loaded identity, action/inputs, independent
assertions and log cursor results.
