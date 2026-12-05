# Civ V live operator capabilities

## 1. Purpose

`civ5-live` is the current WSL-side Civilization V runtime operator:

`Codex/WSL → authenticated Windows relay → relay-owned FireTuner session → Civilization V`

Start VP implementation test plans with this reference and established semantic
operations. Ask Codex for the gameplay action and its independently observable
result. Known routes usually need neither manual UI steps nor arbitrary Lua.
This ChatGPT-facing task-design reference is self-contained for planning focused
live tests. The catalog supplies exact contracts; Codex skills supply execution
and maintenance workflow.

## 2. Location and invocation

Project: `~/civ5/projects/civ5-live/`. Normal invocation:

```bash
python3 ~/civ5/projects/civ5-live/civ5_live.py health --compact
# Shorthand used below:
LIVE="$HOME/civ5/projects/civ5-live/civ5_live.py"
```

Recipes run as `python3 "$LIVE" run RECIPE --param name=value` (repeat `--param`
for multiple inputs). Values are JSON scalars or unquoted strings. Uppercase
placeholders below mean observed IDs, full Type strings, or captured cursors.
Workflow/HTTP catalog entries use their commands below, rather than `run`.

For a predetermined sequence, `python3 "$LIVE" batch plan.json` accepts an ordered
JSON array of `{"recipe":"ID","params":{...}}` entries (`params` is optional).
Whole parameter values can reference an earlier successful result with
`{"$ref":{"step":1,"path":["action","observe","unit"]}}`: step numbers are
one-based; integer path segments are zero-based array indices. Literal inputs and
reference syntax are preflighted, and resolved values are validated before use.
It preflights the whole plan, then reuses the normal guarded runner and independent
checks. Only observations and mutations with built-in independent verification
are eligible; execution stops on failure with partial structured results. It does
not automatically handle interruptions or repair plans. Explicit supported
diplomacy operations are described in [routine interruptions](docs/ROUTINE-INTERRUPTIONS.md).
See the [batch interface](README.md#running-a-predetermined-batch)
for the schema, example, exit codes and recovery limits.

Compact health reports `relay`, `backend`, and FireTuner `connected`,
`session_ready`, `ingame_available`. Require a working relay and backend
`firetuner`. Attach to usable InGame by running `identity` and `snapshot`;
there is no separate attach command. If only a connected/session-ready frontend
exists and starting a game is authorized, call `start-modded --timeout 120`
directly. It owns stage discovery and selected/activated-mod checks. If the
process needs launching, authorized `game start` launches it; observe session/frontend readiness afterward.
Launch acknowledgement alone proves no readiness. Full `health` and `states`
are diagnostics when readiness/startup is unresolved.

Authentication automatically uses `VP_RELAY_TOKEN` or `~/.config/vp-test/token`.
The host comes from WSL's default IPv4 route; TCP 8765 is fixed. Use the existing
relay session, with no direct tuner connection or backend fallback.
`~/civ5/external/tooling/civ5-automation/` is legacy/reference material.

## 3. Capability map

Unless marked **command**, names below are recipes invoked with `run`.
Recipe inputs use `--param`; command flags are shown explicitly. Read helpers
normally default `player` to the active player. Normal gameplay choices use
the active human without switching players. Mutations need task authorization.

### Connection, lifecycle, and identity

| Operation | Purpose / inputs and preconditions | Independent result / boundary |
|---|---|---|
| **Commands** `health --compact`, `health`, `states` | Compact readiness; detailed diagnostics; current context names/IDs. | Connection, frontend availability, and usable InGame are separate facts. IDs change across reloads; duplicate names need current capability/visibility resolution. |
| **Command** `game status` | Relay-owned process status. | Does not establish gameplay readiness. |
| **Commands** `game start`, `game stop`, `game restart` | Fixed bodyless lifecycle operations; authorize launch or loss of the current session as appropriate. | Observe process/session/context transitions. Restart is catalog runtime-tested; standalone start/stop retain `NOT_TESTED` status. |
| **Command** `start-modded --timeout 120` | From frontend with no InGame; starts the currently selected CP/VP profile through normal menu/Start/Begin routes. | Checks selected then activated CP/VP Teasers, completes the visible load gate, requires unpaused InGame and matching `identity`. Does not select mods or rewrite setup. |
| **Command** `wait-ingame --timeout 120` | Waits for an available, unpaused InGame snapshot. | Standalone command does not press Begin/Continue; `start-modded` owns that gate. |
| `identity`, `snapshot`, `turn` | Loaded content/engine metadata; compact readiness/player/capital state (`snapshot` accepts optional `player`); current turn. | Record actual loaded release. Teasers identify VP release; numeric mod versions or DLL GUID alone do not certify it or hash the binary. |
| `frontend.installed`, `frontend.enable-mod`, `frontend.selection` | Explicit mod-selection work only; enable inputs `mod_id`, `version` from installed list. Requires the matching frontend context. | UI compatibility checks apply; independently read `frontend.selection`. Normal startup does not toggle mods. |

Startup resolves IDs at each stage and never automatically replays Start. After
an uncertain transition, inspect the observed stage; use
`start-modded --resume-from frontend.mods-single --timeout 120` only when that
next stage matches. Other resumable stage names are in the catalog. Individual
menu stages remain available for precise recovery, not a routine extra checklist.

### State, UI, legality, and normal actions

| Recipe / command | Purpose and important inputs | Preconditions / verification |
|---|---|---|
| `ui.selection` | Read city-screen flag, selected city/unit, interface mode. | Read current UI state; context existence alone does not prove visibility. |
| **Command** `context-info CityView` (or another indexed name) | Offline exact paired Lua/XML, controls/callbacks, semantic actions, recipe status. | Static index; use runtime selection/states when actual context is in doubt. |
| `ui.tech-award.inspect`, `ui.tech-award.dismiss` | Read a technology notice's visibility/title; dismiss one visible notice through Continue's normal dequeue. **HUMAN_SEMANTIC** for dismissal. | Fresh context discovery on every call; independently inspect before and after dismissal. Another notice can appear, so no automatic queue draining. The one-off route has retained VP 5.4.8/EUI runtime evidence; the new helpers remain **NOT_TESTED** live. |
| `ui.discussion.inspect`, `ui.discussion.resolve` | Recognize the exact friendship-offer/renewal choices (`kind=friendship`) or a button-free acknowledgement (`kind=ack`). Resolve with `action=decline` or `back`, guarded by the observed `player`, `turn`, `title`, `message`. **HUMAN_SEMANTIC; NOT_TESTED live.** | Decline requires explicit task authorization and `authorize_decline=true`; it is a diplomatic decision. No accept or forced Back. One normal callback and one separate postcondition read. [Contracts and examples](docs/ROUTINE-INTERRUPTIONS.md). |
| `ui.leader.inspect`, `ui.leader.close` | Inspect the remaining leader root; normal Goodbye with exact observed `player`, `turn`, `title`, `message`. **HUMAN_SEMANTIC; NOT_TESTED live.** | Requires visible root options, enabled Back, no discussion/trade/war overlay. Independently requires hidden root and `root_up=false`. Never bypass a forced response or replay End Turn. |
| `city.open`, `city.exit` | Normal city-screen open (`city` required) / close (no inputs). **HUMAN_SEMANTIC**. | Open needs an active-player-owned city and closed city screen. Verify `ui.selection.city_screen` and matching city on open; false on exit. EUI tested; other indexed variants have source evidence. |
| `research.available`, `research.inspect` | Live legal Technology Types; current research and queue. Optional `player`. | `available` uses native `CanResearch`; an empty pre-first-city set is valid. Inspect queue positions are one-based; `current` is a numeric tech ID. |
| `research.choose` | Normal research choice; required `tech=TECH_TYPE`. **HUMAN_SEMANTIC**. | Active living human turn, unpaused single player, currently legal tech, no free-tech choice. Helper separately verifies current tech and queue on the same turn. |
| `city.constructible`, `city.trainable` | Native production legality; explicit owned `city`, optional `player`. Constructible `kind=building` (default) or `project`. | Full Types from `CanConstruct` / `CanCreate` / `CanTrain`; separate ID namespaces. These do not establish purchase eligibility or permission to change puppet production. |
| `production.choose` | Normal EUI plain-click production; required `city`, `kind=building` or `unit`, `type=FULL_TYPE`. **HUMAN_SEMANTIC**. | Active living human turn, unpaused single player, owned non-puppet city, native legality. Appends exactly one order while preserving the existing queue. Separate `production.inspect` verification is built in. Building branch tested live; unit branch source/mock verified. |
| `production.inspect` | Read queue orders; optional `player`, `city` (default capital). | An explicit `city` must resolve to that player's owned city or the helper fails; only omission selects the capital. Returns player/city/turn identity and numeric order/item IDs; queue indices are zero-based. |
| `production.automation` | Normal governor production task; required owned non-puppet `city` and boolean `enabled`. **HUMAN_SEMANTIC; source/mock verified, NOT runtime-tested.** | Active living human turn, unpaused single player. Uses an explicit-city network task with queue-clearing modifiers off. Independent observation checks the flag, existing queue preservation and nonempty active production when enabling; also reports the end-turn blocker. |
| `production.automation.inspect` | Read automation flag, complete queue, active-production flag and native/UI end-turn blocker; required `city`, optional active `player`. | Exact owned city, no capital fallback. A remaining blocker does not invalidate an otherwise successful automation change. Source/static verified; no live recipe validation yet. |
| `unit.actions` | UnitPanel-shaped legal/visible actions for current UI selection; optional `unit` asserts the head-selected ID. | Does not select units. Group selection affects legality. Returns full action Types, display/handleability and partial follow-up hints; `detailed=true` adds scalar metadata. No generic action dispatcher. |
| `unit.found-city-action` | Preferred normal founding action; required `unit=UNIT_ID`. **HUMAN_SEMANTIC**. | Matching single selected owned ordinary `UNIT_SETTLER`; handleable `MISSION_FOUND`; active living human turn, unpaused single player; no confirmation/interface follow-up. Separately verifies owned city at the plot and consumption of that exact settler. **RUNTIME_TESTED in VP 5.4.8/EUI.** |
| `turn.blocking`, `turn.units-skip`, `turn.end` | Diagnose blockers; normal ready-unit skip; normal End Turn. No inputs. | See blocker sequence below. Skip/end are **HUMAN_SEMANTIC**; never force required decisions. End response is dispatch evidence only. |
| **Command** `wait-turn BASELINE --timeout 60` | Bounded read-only wait for `turn > BASELINE`. | Supply `turn.end`'s returned `before`. A greater turn independently proves advancement; no write/retry occurs. |
| `types.resolve` | Resolve required `name=FULL_TYPE` in the running DB. | Returns the runtime ID; never transplant IDs from reference DBs. |

Three source-only API references are available through `show`, with automatic
dispatch disabled: `unit.can-move-or-attack-into` documents the combined predicate
and integer destination argument 4; `unit.generate-path` documents VP's path-node
table without issuing movement; `production.can-continue` requires explicit order
fields and does not read the queue implicitly. They establish VP 5.4.8 binding
contracts, with live arguments/semantics still untested. Consult these references
when designing a bounded query; they do not supply tested movement operators.

### Focused observations and evidence capture

All following snapshot recipes are catalog `RUNTIME_TESTED` and read-only.
Optional `player` selects the observed player; explicit owned-object IDs remain
necessary where shown.

| Recipe / command | Inputs beyond optional player | Observations useful for tests |
|---|---|---|
| `snapshot.player` | None | Identity/team, active player/turn, counts, treasury/rates, happiness, current research. |
| `snapshot.cities`, `snapshot.units` | Paging | Sparse IDs; city coordinates/population/HP/production; unit coordinates/HP/movement/XP/readiness/strength. |
| `snapshot.city` | Required `city` | City HP/population, six yield rates, net food/growth, specialists, production. |
| `snapshot.city.plots`, `snapshot.city.buildings` | Required `city`; paging | Radius plots, worked/forced flags/yields/raw terrain resources; separate real/free building counts and Types. |
| `snapshot.unit.promotions` | Required `unit`; paging | Current promotion membership with full Types. |
| `scenario.unit.inspect` | Required `player`, `unit`; optional `promotions=true` | One specified unit's numeric Type/owner/position/raw movement/XP/combat setup. With `promotions=true`, also full unit `type`, `turn`, `move_denominator`, and complete `promotions` membership as `{FULL_PROMOTION_TYPE: true}`; `{}` means none. One request, no paging. **RUNTIME_TESTED** on nonempty Warrior membership; empty membership and response bounds were not exercised live. |
| `snapshot.techs`, `snapshot.resources` | Paging | Team technology membership; resource available/total/used/import/export balances. |
| **Command** `capture --limit 20` | Optional `--player`; `--limit` 1–50 | Catalog workflow `snapshot.empire`: player summaries bracketing first pages of cities, units, techs, resources; context IDs and consistency flags. Always `atomic=false`; no screenshot. |

Paging means optional `after=-1`, `limit=20` (range 1–50). While `more=true`,
pass the returned `next_after` as `after`; these are IDs, not dense indices.
This also applies to legality/action lists. City-plot IDs are local radius
indices. Multi-request observations are not atomic, even on the same turn.
Debug snapshots may reveal hidden resources/plots. Exact `100`/`xp100` values
are hundredths; movement is raw engine units plus its denominator. City food
rate is net food; cached getters are read without forced refresh.

## 4. Human semantics and test-only routes

| `action_semantics` | Meaning / use |
|---|---|
| `HUMAN_SEMANTIC` | Normal UI callback/event or game semantic action. Prefer this for ordinary gameplay tests; physical mouse input is unnecessary. |
| `DIRECT_GAMEPLAY_API` | Lower-level gameplay route. `unit.found-city` uses `PushMission`; required `player`, `unit`, matching `type`. Runtime-tested fallback; independently verify city creation and settler consumption. Prefer the tested human-semantic action route above when applicable. |
| `TEST_INSTRUMENTATION` | Direct state/queue manipulation for explicit tests. `research.queue` requires `tech`, optional `player`, `append=false`; `production.queue` requires `building`, optional `player`, `city`, `append=true`. These are superseded by `research.choose` / `production.choose` for normal choices. |
| `SCENARIO_SETUP` | Controlled fixture preparation that bypasses the mechanic under test. Does not prove normal gameplay can produce the state. |

`execution_policy` is separate: runtime-tested instrumentation is not preferred
merely because it is tested; a `research-only` recipe is refused before dispatch.
Reads have their own classification, not a mutating action semantic.

For a guarded instrumentation smoke test, **command**
`gold-roundtrip --delta 17` (optional `--player`) reads, changes, independently
checks, restores, and checks treasury again. Delta must be 1–1,000,000; fractional
initial gold is refused. No turn may advance or concurrent balance change occur.
Restoration conflicts need inspection, not a guessed inverse write.

Scenario setup requires an authorized unpaused single-player test game, explicit
IDs/full Types, and no active-human switch. The 15 setters below return a
`before` and a separate `observed` read; their matching `scenario.*.inspect`
helpers check requested fields, not every downstream effect.

| Setup recipes | Required inputs / material restrictions | Independent read |
|---|---|---|
| `scenario.unit.spawn` | `player`, `type`, `x`, `y`; ordinary land/sea unit, empty compatible non-city plot; excludes religious/air units. | `scenario.unit.inspect` |
| `scenario.tech.set` | `player`, `tech`, `present`; team-wide, nonrepeatable, known prerequisites for grant / no known direct dependents for removal. | `scenario.tech.inspect` |
| `scenario.building.set` | `player`, `city`, `building`, `kind=real` or `free`, `count` 0–100; zero removes. | `scenario.building.inspect` |
| `scenario.city.found`, `scenario.city.population`, `scenario.city.heal` | Found: `player`, `x`, `y`, empty `CanFound` site, no settler consumed. Others: `player`, `city`; population also `count` 1–100; heal sets damage zero. | `scenario.city.inspect` |
| `scenario.unit.heal`, `scenario.unit.moves`, `scenario.unit.attacks` | `player`, `unit`; respectively zero damage, current maximum movement, reset attack counter. Attack reset needs combat unit with movement; does not reset other turn flags. | `scenario.unit.inspect` |
| `scenario.unit.xp`, `scenario.unit.promotion` | `player`, `unit`; XP: required `xp100`, optional `ready` (omitted preserves readiness); promotion: required `promotion`, `present`, ordinary acquirable grant, no timed/plague promotions. | `scenario.unit.inspect` (optional `promotion`) |
| `scenario.plot.terrain`, `scenario.plot.feature`, `scenario.plot.resource` | `x`, `y`, plus `terrain`, `feature`, or `resource` and `quantity` 0–100. Empty unowned unimproved route-free non-wonder plots only; see restrictions below. | `scenario.plot.inspect` |
| `scenario.player.resource.adjust` | `player`, full `resource` Type, `delta` -1000..1000 (nonzero), `turn`, `expected_total`, `expected_used`, `disposable=true`. Living major player only; authorized disposable unpaused single-player fixture. | `scenario.player.resource.inspect` (`player`, `resource`) |

Inspection inputs match the targeted object: `player,unit`; `player,tech`;
`player,city,building`; `player,city`; or `x,y`. `scenario.unit.spawn` (land
Warrior), `scenario.unit.xp` (including explicit `ready=true`),
`scenario.unit.promotion` (Shock I grant), `scenario.unit.inspect` (including
nonempty `promotions=true`), and player-resource inspect/adjust (Paper +2 with
zero consumption) have recorded VP 5.4.8 live evidence. Other setup mutations
remain `NOT_TESTED`; these successful variants do not certify unexercised
branches. See the [integrated test report](validation/integrated-live-2026-11-16/report.md)
for the CP/VP/EUI plus Envoy Rework configuration and exact observations.

To inspect or adjust player resource capacity, use the current accounting read;
`total` includes imports, minor resources and siphoning, with exports deducted.
`used` is consumption and `available` is total minus used, including deficits.
For example, **only if** the read reports turn 115, total 3 and used 2:

```bash
python3 "$LIVE" run scenario.player.resource.inspect --param player=0 --param resource=RESOURCE_PAPER
python3 "$LIVE" run scenario.player.resource.adjust --param player=0 --param resource=RESOURCE_PAPER --param delta=2 --param turn=115 --param expected_total=3 --param expected_used=2 --param disposable=true
```

`disposable=true` acknowledges the required authorization/fixture scope; it cannot
prove either. The setter resolves the exact full Type to its live ID, rejects
artifacts and minor/barbarian/dead players, and checks turn, total and used before
one write. Expected and resulting totals are bounded to +/-1,000,000; used is
0..1,000,000. Negative totals/availability are allowed. Independent verification
requires matching player, turn, Type, resource ID, total+delta, unchanged used and
the corresponding availability. A timeout or mismatch stops with available
evidence; no replay or automatic inverse follows.

**VERIFIED_IN_SOURCE (VP 5.4.8):** `CvLuaPlayer::lChangeNumResourceTotal` maps Lua
`(resourceID, delta, false, true)` to the signed event-resource balance in
`CvPlayer::changeNumResourceTotal`, with monopoly checking enabled. This balance
sits outside the strategic/religious multiplier calculation in
`getNumResourcesFromOther`, so the raw delta adjusts aggregate total. It does not
edit map resources; `scenario.plot.resource` remains the plot-placement operation.
Positive luxury changes can trigger instant yields and highest-quantity history;
monopoly/corporation effects, all-player siphoning updates and UI dirtying can
follow. An inverse delta does not undo those effects. Verification covers the
target accounting, not downstream history/yields or other players. The resource
recipes are **RUNTIME_TESTED** for the recorded Paper 0/0/0 to 2/0/2 adjustment;
other resource/guard variants remain unexercised live. Exact source anchors are
in their catalog entries.

For one unit's state plus all promotion membership in a single read:

```bash
python3 "$LIVE" run scenario.unit.inspect --param player=0 --param unit=UNIT_ID --param promotions=true
```

Use an observed owner-scoped unit ID. Existing `unit_type`, `moves`, `max_moves`
and optional singular `promotion=FULL_TYPE` retain their meanings. The combined
branch scans `GameInfo.UnitPromotions()` using `IsHasPromotion`, including hidden
and currently unacquirable memberships. It returns at most 2048 held promotions
and requires Type strings of at most 256 bytes; exceeding either bound is an
error, never a partial membership result. This bounds JSON below the existing
8 MiB response limit, even with escaping. The default branch skips this scan and
retains its prior runtime evidence; the combined branch additionally has live
coverage for nonempty Warrior membership. Existing paged snapshots remain useful
for list browsing.

Terrain edits preserve land/water class and need no feature/resource. Feature
placement needs compatibility and no resource; `feature=NONE` removes except on
river desert. Resource placement needs compatibility and positive quantity;
`resource=NONE quantity=0` removes; special/artifact resources are excluded.
These are restricted fixture edits, not a general map editor.

Inspect exact setup warnings with `show` when planning a fixture: technology can
change eras/unlocks/queues, free buildings can replace real buildings and clear
production, population can trigger birth yields. Scalar restoration is not a
transaction. No automatic inverse/replay follows a refusal, uncertain write, or
verification failure. IGE need not be running or installed.

## 5. Standard live-test pattern

1. Compact health; attach to usable InGame or use the authorized startup route.
2. Record `identity` and baseline `snapshot`; establish the actual loaded VP
   profile. Capture `logs lua --cursor-only` before test actions.
3. Inspect only necessary objects/legality. Use observed IDs and full Types;
   call known semantic recipes directly when their contracts fit.
4. Perform the authorized action. Reuse the helper's separate observation when
   it proves the requested effect; otherwise use a targeted independent read.
5. If requested, end the turn, handle a confirmed refusal as below, and verify
   advancement with `wait-turn` using the pre-dispatch turn.
6. Restore temporary state where the contract supports restoration. Normally
   finish with one general `snapshot`, targeted research/production verification
   if still needed, and one incremental Lua log read. Stop once the requested
   actions and turn transitions are established and logs checked.

A timed-out or uncertain write may have succeeded. Inspect state before any
further action; never automatically resend a mutation. Bounded waits observe
asynchronous transitions without holding an action lock while sleeping.

## 6. Turn blockers

`turn.end` checks the active turn and native `CanDoControl(CONTROL_ENDTURN)`
before dispatching `Game.DoControl`. On a **confirmed preflight refusal**:

1. Read `turn.blocking` (live enum name, notification, native/UI can-end flags,
   turn status, and `city_screen`).
2. If `city_screen=true`, run `city.exit`, then `turn.blocking` to independently
   confirm closure. Resolve the screen before consuming gameplay actions.
3. For `ENDTURN_BLOCKING_PRODUCTION`, choose a live-legal item with
   `production.choose`. In an authorized disposable test where production is not
   under examination, `production.automation --param city=CITY_ID --param enabled=true`
   is also acceptable. Enabling from off with no current production invokes the
   governor immediately; existing orders are preserved. Already-enabled empty
   cities are refused because setting the same flag does not retry selection.
   The helper independently checks the flag and queue, but **does not guarantee
   end-turn clearance**. Re-read `turn.blocking` after normal notification updates;
   another city or decision may still block. Never force-dismiss the production
   notification. This recipe remains **NOT_TESTED in Civ V**.
4. If `ENDTURN_BLOCKING_UNITS` remains and skipping ready units is authorized,
   run `turn.units-skip` once, then `turn.blocking` to verify clearance. This is
   normal ready-unit `MISSION_SKIP` behavior; it does not move units. Other
   blockers require their actual normal decisions, not generic forced clearing.
5. Retry `turn.end` once after clearance; use its returned `before` with
   `wait-turn BASELINE`. An acknowledged/uncertain dispatch must not be retried.

After a verified advance, new units blockers are normal as units regain actions;
they do not invalidate the previous turn's completion. A wait timeout requires
diagnosis, not another End Turn.

## 7. Research, production, and founding

**Research:** `research.available` → `research.choose --param tech=TECH_TYPE`.
The choice uses normal `Network.SendResearch`, with no free-tech, steal, or
Shift queue choice. Its independent `research.inspect` verifies current ID and
queued Type. For a first-city opening test with zero cities, found first, then
query research; an empty pre-city legal set is not a failure.

**Production:** query the relevant category:
`city.constructible --param city=CITY_ID` or `city.trainable --param city=CITY_ID`.
Choose via `production.choose --param city=CITY_ID --param kind=building --param type=BUILDING_TYPE`
(or `kind=unit`, `type=UNIT_TYPE`). Normal plain-click semantics append and
preserve the queue head; this is not a replace operation. Buildings already
queued are refused. Inspect with `production.inspect --param city=CITY_ID`,
checking the returned city ID and order/item queue. Projects can be queried,
but `production.choose` supports only buildings/units. No CityView open is
required by the choose helper.

**Founding:** obtain the selected unit ID from `ui.selection`; consult
`snapshot.units` as needed and `unit.actions` for handleable `MISSION_FOUND`.
Call `unit.found-city-action --param unit=UNIT_ID` with that explicit ID. It
rechecks single selection and ordinary settler/action requirements, invokes `Game.HandleAction`, then separately observes the city
at the original plot and that exact unit's disappearance. Recorded VP 5.4.8/EUI
runs verified this route; the lower-level fallback and scenario founding have distinct semantics.

## 8. Static facts versus live legality

Use DB / `GameInfo` for static definitions, yields, capability flags, and
candidate Types. Use the running engine for whether a particular current unit,
city, or player can act now. Native legality helpers already exist; do not
reconstruct legality from prerequisite tables. Static reference DB IDs and
values need not match the loaded content. Keep the actual returned full Types
and runtime object IDs in test instructions/evidence.

## 9. Logging and evidence

**Commands:** `logs lua --cursor-only` returns only `log`, `cursor`, `reset`;
save that byte-offset cursor. Finish with `logs lua --cursor BASELINE_CURSOR`
to read the bounded incremental slice. Other whitelisted log names are
`database`, `xml`, `connection`, `connection-pipe`; use them for relevant
load/data/connection failures. Normal `logs lua` returns content. Cursor-only
suppression is client-side.

Record loaded version/profile evidence, action and inputs, current object IDs,
baseline/observed/restored values as applicable, assertion results, turn
transition, and final log cursor/reset outcome. Structured reads normally
suffice; full capture is optional. `reset=true` means recreation/truncation:
inspect the returned slice and report it. An empty tail proves neither the
whole file nor earlier runs clean. Earlier log reads can diagnose concrete
failures; bounded observations normally suffice.

`RUNTIME_TESTED` requires actual game execution. Source checks, mocks, historical
reports and a successful relay acknowledgement carry narrower evidence. A native
crash interrupts the test: preserve the last acknowledged action, cursor,
build identity and matching artifacts; temporal proximity does not prove cause.

## 10. When to inspect deeper sources

Use [recipes.json](recipes.json) / `show RECIPE` for genuinely unknown inputs,
constraints, status, evidence, profile compatibility or a contract mismatch.
Use [ui-contexts.json](ui-contexts.json) / `context-info NAME` for exact context
pairs; [civ5_live.py](civ5_live.py) and `lua/` define executable behavior.
[helper-sources.json](helper-sources.json) records snapshot provenance;
[corpus.json](corpus.json) and the user-level Civ V source map define approved roots.

For an unresolved UI/runtime operation: known recipe → narrow live query →
exact active UI Lua/XML → current shipped/VP Lua usage → binding/source when
material semantics remain unclear. A missing recipe alone does not require a
C++ trace. An unresolved safe route, new API/unclear contract, contradiction or
native/implementation defect needs research rather than a speculative test step.
New Lua API use requires verified exposure and arguments; C++ method existence
does not imply Lua exposure. Broader mechanics need implementation audits.

## 11. Boundaries

- `frontend.return-menu` is runtime `INTERRUPTED`, `research-only`, and blocked
  from normal dispatch; even `discard=true` does not bypass that policy.
  `frontend.save-load` is also research-only. `frontend.save-open` /
  `frontend.saves` are provisional, untested UI operations, not a supported
  end-to-end save workflow. See [MENU-AND-SAVES.md](docs/MENU-AND-SAVES.md).
- Windows access is limited to relay-supported operations: no arbitrary shell,
  Windows file/path/PID input, direct process/tuner access, or alternate backend.
  This runner provides no native debugger, crash-dump collection, source build,
  DLL deployment, or mod installation command.
- Action discovery does not provide generic movement/combat/targeting dispatch
  or automatic policy/religion/diplomacy decisions. Use a known specific route
  or resolve the missing operation. Callback state and follow-up matter.
- No atomic/full-world export, generic scenario rollback, ownership/citizen
  editor, air/religious spawn, or broad recursive technology editing is supplied.
  Setup and debug snapshots do not reproduce fog/spy/player visibility policy.
- `SOURCE_VERIFIED` does not guarantee runtime acceptance. Unit-production choice
  retains the narrower status stated above. Catalog status is per recipe/branch,
  not every UI variant; founding-action runtime evidence is for VP 5.4.8/EUI.

## 12. Authority and staleness

Use this reference to design tasks, fixtures and assertions without loading
Codex execution skills. The current catalog and implementation govern exact
executable contracts, and the running engine establishes current state/legality.
The pinned runtime/research profile does not select the source or baseline for
unrelated VP implementation tasks. If this summary disagrees with current code
or observations, resolve the mismatch before relying on it. Codex execution
policy remains in AGENTS and the runtime skills.

Founding-action runtime status is backed by
[recorded benchmark outputs](validation/founding-action-runtime.json). Earlier
reports retain their original test scope; current per-recipe status is in the catalog.

| Metadata | Value |
|---|---|
| Purpose | Task-design capability reference for VP implementation and focused live tests |
| Updated | 2026-10-27; task-design/ownership clarification; no new runtime claims or game launch |
| Source/profile | VP 5.4.8; `~/civ5/baseline/vox-populi/5.4.8/`; `7307aefdf985a4f401a7996a896283557b896e2b` from current corpus and validator; runtime identity must still be checked |
| Prior catalog validation | 77 recipes; 67 rendered Lua templates; `STATIC_VALIDATED`; Lua 5.1 syntax checked with a temporary compiler (historical check, not a current compiler guarantee) |
