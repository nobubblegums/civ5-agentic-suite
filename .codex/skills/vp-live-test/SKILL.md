---
name: vp-live-test
description: Execute and verify Civ V / Vox Populi gameplay tests through the existing authenticated Windows relay and recorded recipes. Use for live game-state reads, controlled mutations, independent assertions, turn waits, log checks and restoration.
---

# Live gameplay testing

Use `query → act → independently verify` through the existing WSL → authenticated
relay :8765 → relay-owned native FireTuner session. The runner automatically uses
`VP_RELAY_TOKEN` or `~/.config/vp-test/token` and WSL's default IPv4 route. Require
backend `firetuner`; no VD/custom IPC fallback, direct tuner socket, Windows
file/process access or general shell endpoint.

The pinned runtime/research profile is VP 5.4.8. Read
[source-map.md](../../references/civ5/source-map.md) only for unclear authority or
version; search its approved roots, never the whole workspace. This profile does
not select another task's implementation repository.

## Choose a route

For normal gameplay prefer a verified `HUMAN_SEMANTIC` recipe, then the exact
normal UI callback/semantic action, then a lower-level gameplay API if needed.
`TEST_INSTRUMENTATION` and `SCENARIO_SETUP` serve authorized fixture/state tests
or the absence of a safe normal route. Runtime status, `action_semantics` and
`execution_policy` are separate; tested instrumentation is not automatically the
preferred route. Research-only dispatch remains blocked.

Use native live legality for the particular current object. DB / `GameInfo`
answers static questions and filters candidate Types, never proves current
legality. Use observed runtime IDs/full Types, not snapshot DB IDs.

Known named operations run directly when inputs, preconditions and active-profile
compatibility are established. Use `show RECIPE` for genuinely unknown contracts
or a mismatch, not routine rediscovery; no full catalog or source read is needed.
Exact inputs, special cases and recipe-specific verification live in the catalog.

Prefer `batch PLAN.json` for predetermined supported sequences whose parameters
and intended effects are established. Propagate returned values with whole-value
references such as `{"$ref":{"step":1,"path":["action","observe","unit"]}}`;
step numbers are one-based. Only observations and mutations with existing
independent runner verification are eligible. Run `turn.end` and acknowledgement-only
UI operations separately; research-only recipes remain blocked. The agent still
plans, interprets observations and responds to unexpected state: use individual
operations when the next action depends on an uncertain or branching outcome.
See the [batch interface](../../../civ5/projects/civ5-live/README.md#running-a-predetermined-batch)
and [capability reference](../../../civ5/projects/civ5-live/CIV5_LIVE_CAPABILITIES.md)
for contracts and examples.

```bash
LIVE="$HOME/civ5/projects/civ5-live/civ5_live.py"
python3 "$LIVE" health --compact
python3 "$LIVE" run identity
python3 "$LIVE" run snapshot
python3 "$LIVE" logs lua --cursor-only
python3 "$LIVE" run ui.selection
python3 "$LIVE" run unit.actions
python3 "$LIVE" run unit.found-city-action --param unit=UNIT_ID
python3 "$LIVE" run research.available
python3 "$LIVE" run research.choose --param tech=TECH_TYPE
python3 "$LIVE" run research.inspect
python3 "$LIVE" run city.constructible --param city=CITY_ID
python3 "$LIVE" run city.trainable --param city=CITY_ID
python3 "$LIVE" run production.choose --param city=CITY_ID --param kind=building --param type=BUILDING_TYPE
python3 "$LIVE" run production.choose --param city=CITY_ID --param kind=unit --param type=UNIT_TYPE
python3 "$LIVE" run production.inspect --param city=CITY_ID
python3 "$LIVE" run turn.blocking
python3 "$LIVE" run city.exit
python3 "$LIVE" run turn.units-skip
python3 "$LIVE" run turn.end
python3 "$LIVE" wait-turn BASELINE
python3 "$LIVE" logs lua --cursor BASELINE_CURSOR
```

These are syntax examples, not a checklist. `unit.actions` reads the current
selection without changing it; founding needs the matching single selected
ordinary settler and a handleable `MISSION_FOUND`. Research uses the normal
`Network.SendResearch` route; production uses EUI plain-click append semantics.
Verify with `research.inspect` / explicit-city `production.inspect` directly.
The catalog distinguishes their instrumentation/fallback alternatives.

## Execute and verify

Retain the full execution-tool result for consequential or long-running commands,
including stdout/stderr and exit status when available; keeping only `output`
can discard a still-running command's `session_id`. Poll that session with
`write_stdin` until a terminal result, or explicitly record why it remains
unresolved. If an outer `functions.exec` yields a cell ID, resume it with
`functions.wait`, then retain and inspect the nested command result too: outer
completion does not prove the terminal command completed. Empty immediate output
is not success. Preserve critical startup/mutation structured results or errors
in task evidence; ordinary small reads can remain in task output without separate
files. If a result is unavailable, retain the command/session identifiers and
last acknowledged operation, inspect live state and use established recovery;
never replay a possibly executed mutation because its output was lost.

1. Check compact health. Attach to usable exact InGame; a connected/session-ready
   frontend without InGame is valid for authorized startup. Use
   `$civ5-runtime-control` and `start-modded --timeout 120` directly for that route;
   it owns frontend discovery and selected/activated-mod checks. Use extra state
   diagnostics only for unresolved readiness/startup. Lifecycle actions require
   task authorization.
2. Record `identity` and baseline `snapshot` once InGame is usable. Establish the
   actual loaded VP release from runtime/activated metadata before calling a run
   VP 5.4.8-tested. A clean checkout or missing VP method does not settle loaded
   identity. Do not repeat startup checks already completed by the helper.
3. Capture relevant baseline values and `logs lua --cursor-only`. Normally read
   the incremental Lua log once after final observations; read earlier to
   diagnose a concrete failure. Database/XML logs serve relevant load/data faults.
4. Query needed objects/legality, perform the smallest authorized action and
   independently observe its effect. Reuse a helper's separate postcondition
   read when it still proves the assertion; a dispatch acknowledgement alone
   does not. Other blockers require their actual normal choices.
   Batch success establishes individual recipe postconditions; separately verify
   the mechanic under test when those checks do not prove its assertions.
5. For a confirmed End Turn **preflight refusal**, read `turn.blocking`. If
   `city_screen=true`, use `city.exit`, then independently confirm closure with
   `turn.blocking`. Only afterward, if the units blocker remains and skipping
   is authorized, use `turn.units-skip` and verify clearance. Retry `turn.end`
   once after clearance, then `wait-turn` with its returned pre-dispatch `before`.
   Never replay an acknowledged or uncertain dispatch. A completed turn needs
   the independent advancement observation.
   For a production blocker, choose a live-legal item with `production.choose`.
   In an authorized disposable test where production is not under examination,
   `production.automation --param city=CITY_ID --param enabled=true` is an
   acceptable governor choice (source/mock verified; not yet runtime-tested).
   It preserves existing orders and independently checks the flag and queue.
   Re-read `turn.blocking` after normal notification updates; do not force-clear
   production notifications or assume automation clears every blocker. See the
   [toolkit blocker guidance](../../../civ5/projects/civ5-live/CIV5_LIVE_CAPABILITIES.md#6-turn-blockers).
6. Restore temporary state only under the operation's recorded guards. Gold
   roundtrip rejects fractional balances and guards turn/balance; never guess an
   inverse after concurrent changes, disconnects or restoration conflicts.
7. Keep final verification bounded by unresolved assertions: normally one final
   snapshot, needed targeted observations and the incremental Lua log. Once
   actions/turn transitions and logs are checked, stop. A new turn's blockers
   are irrelevant unless the task asks to end that turn too. Extra read-only
   observations alone do not require another log tail. With `reset=true`, report
   truncation/recreation and inspect the bounded slice; an empty tail does not
   prove the entire log clean.

Use bounded waits for asynchronous effects and sleep outside action locks.
After a timeout or uncertain write, inspect state before further action; never
retry a mutation automatically. For a failed or uncertain batch step, inspect
partial results and current state; never blindly rerun the batch.
Scenario setters bypass mechanics and scalar restoration is not a transaction;
use their recorded side-effect/rollback limits.

## Escalation and interruption

For diplomacy interrupting an **acknowledged End Turn**, never redispatch End
Turn. Use `ui.discussion.inspect`; for a recognized, authorized response use
`ui.discussion.resolve` with exact freshly observed identity guards. Resolve a
subsequent acknowledgement with `action=back`. If a separate leader root remains,
use `ui.leader.inspect`, then `ui.leader.close` only when it advertises Goodbye.
Reuse each helper's independent postcondition read, then independently verify the
original transition with `wait-turn BASELINE` using the original pre-dispatch turn.
See [routine interruption contracts](../../../civ5/projects/civ5-live/docs/ROUTINE-INTERRUPTIONS.md)
for supported cases, inputs and examples; do not repeat source research for them.

When the user has authorized disposable gameplay testing **and the assigned test
explicitly permits resolving unrelated diplomatic interruptions**, the executor
may perform the specifically authorized recognized routine declines without
separate approval for each occurrence. Pass `action=decline` and
`authorize_decline=true` explicitly; authority comes from the original testing
assignment, never an inferred permission or disposable status alone. No default
authorization applies to ordinary gameplay or unspecified sessions. This does not
authorize acceptance, war, trades, promises or decisions beyond the specified
declines. A friendship offer outside this scope needs a task decision before acting.

Unknown dialogs, ambiguous contexts, failed postconditions and uncertain writes
stop the routine sequence and return control to the agent for investigation; do
not repeat the action, force Back or resolve arbitrary dialogs. These operations
are explicit; End Turn and waits never silently handle interruptions.

For a gap: narrow live query → exact active UI context's paired Lua/XML
(`states`, `ui.selection`, `context-info NAME`) → current shipped/VP Lua usage →
binding/C++ only as needed. Prefer the real callback or underlying semantic
operation; callbacks depending on selection/control/popup/interface state must
not be called blindly. Physical mouse input is a last resort. Do not invent APIs.

Escalate to `$civ5-lua-research` for an unresolved safe route, new API/unclear
contract, contradictory observation or native/implementation debugging. Finish
safe active work before broad archaeology or recipe hardening unless blocked.
Runtime-tested helpers do not require renewed binding inspection on every call.

A native crash makes the test `INTERRUPTED`. Preserve the last acknowledged
operation, log cursors, exact build and matching crash artifacts. Temporal
proximity to Lua/FireTuner does not prove cause. The recorded return-to-frontend
incident remains unresolved/research-only; see
`~/civ5/projects/civ5-live/validation/crash-analysis.md` when investigating it.

## Evidence and handoff

Record version, recipe/inputs, current contexts/IDs, baseline/observed/restored
values, assertions, log cursor/reset outcomes and exact errors in task output or
`civ5-live/validation/`. Use public evidence labels from `~/.codex/AGENTS.md`;
`RUNTIME_TESTED` requires actual Civ V execution. Never update runtime status from
mocks, source reads or prior reports. Capture newly resolved reusable contracts
only at task completion via `$civ5-knowledge-capture`; known execution needs none.

Broader mechanic analysis belongs to `$vp-audit`, effective data to
`$vp-db-validation`, implementation handoff to `$vp-final-verification`.
They are not prerequisites for known runtime operations. Installed-file or VP
source edits require separate task scope.
