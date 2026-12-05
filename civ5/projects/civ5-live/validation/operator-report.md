# Runtime-first operator validation

The operator path is now: verified recipe → live query → exact context Lua/XML
→ known Lua/external usage → binding if needed → C++ only as a late fallback.
The three existing runtime skills and their shared source-map/lookup guidance
were updated. No skill, framework, relay transport or VP/game-source change
was added. Nothing was committed or staged.

## Helpers and context lookup

- `unit.actions`: read-only current-selection enumeration using VP UnitPanel's
  `GameInfoActions`, visibility test and `Game.CanHandleAction`. Full Types,
  IDs/subtypes, display/handleability flags and scalar mission/command metadata
  are preserved. Optional unit ID asserts the selected head; it does not select.
- `research.available`, `city.constructible` (building/project) and
  `city.trainable`: native current legality, explicit city IDs, bounded pages.
  Purchase eligibility and puppet production permissions are separate.
- `ui.selection`, `city.open`: small current-selection observation and normal
  owned-city UI opening. `city.exit` now has actual independent runtime evidence.
- `turn.blocking`: resolves the running `EndTurnBlockingTypes` names and returns
  UI.CanEndTurn/city-screen state. `turn.units-skip` is retained. Refused preflight
  → blocker query → normal handling → independent clearance → at most one retry;
  acknowledged/uncertain End Turn dispatches are never replayed.
- `context-info NAME`: offline paired paths, controls/callbacks, semantic actions
  and recipe runtime statuses from `live/ui-contexts.json`. Covers CityView,
  UnitPanel, GameMenu, ExitConfirm, LoadScreen and the five mod-start contexts,
  including known aliases and EUI/non-EUI distinctions. Visibility is queried
  live; static metadata does not prove an active override.

No generic `unit.action` was added. UnitPanel's `Game.HandleAction` can invoke
confirmation, target/interface modes, promotions, global controls or irreversible
orders. Handleability and partial follow-up metadata do not establish a generic
safe dispatch contract. Use existing action-specific recipes such as founding.

## External reuse

Only focused introspection searches in the approved MCP, VD, IGE and Vern roots
were performed. Small MIT `civ-v-linux-mcp` research/production legality filters
were adapted, with revision/file hashes and changes in `helper-sources.json` and
existing MIT notices. Its arbitrary-unit action reconstruction was not imported:
selected-unit VP UI semantics answer the intended button question directly.
VD/IGE remain reference-only; Vern/MCP supplied no further isolated helper needed
for this change. No transport, policy, export or process framework was imported.

## Completed runtime checks

Runtime identity: activated CP/VP Teasers identify 5.4.8, EUI compatibility active;
engine 1.0.3.279. This is metadata evidence, not a new DLL binary/hash certification.

The first session completed all main checks on turn 0 before the usage interruption:

- Selected settler 1001 at (23,34) exposed handleable `MISSION_FOUND`; query and
  explicit-other-unit refusal left selection unchanged. The known normal mission
  consumed it and produced owned city 1032 Carthage at that plot, independently read.
- CityView context 137's ReturnToMapButton/ExitCityScreen callback uses
  `Events.SerialEventExitCityScreen()`. Normal open/exit completed; independent
  `UI.IsCityScreenUp()` observations confirmed true/false and world unit selection.
- Selected warrior 1002 offered different actions without founding. Research was
  unavailable before a city, then five native legal technologies appeared afterward.
  City queries returned two buildings, four units and no projects. Individual native
  legality helper requests took 0.037–0.043 seconds including relay overhead.
- Normal legal Monument/Pottery choices exposed the actual ready-unit blocker.
  Existing `turn.units-skip` changed ENDTURN_BLOCKING_UNITS to
  NO_ENDTURN_BLOCKING_TYPE, with both end-turn preflight flags true and unit plots
  unchanged. No artificial fixture or forced turn was used; the turn was not advanced.
- Incremental Lua log: reset=false; no Runtime Error/stack traceback/ERR lines in
  the final captured slice. This is not a claim about the whole historical log.

Two early expected-refusal assertions used the wrong relay error text/code; these
were harness failures before gameplay mutation. The relay reports
LUA_EXECUTION_ERROR with `ERR:`. Corrected checks passed; raw history is retained.
After the user closed the completed game, recorded mod-start opened a fresh game.
Read-only checks reproduced all five settler actions via limit=1 pagination,
agreed with an independent native query, and preserved selection/baseline. Old
session IDs were not reused to mutate the new game. The fresh game remains open.

Evidence: `operator-runtime.json`, `operator-probe.json`, `operator-fresh.json`.
Only the exercised recipes were promoted to RUNTIME_TESTED. Non-EUI variants,
return-to-menu and save loading were not newly runtime tested.

## Lookup measurements

One rg/sed invocation is one source lookup, including filename discovery/misses.
Runtime counts are high-level read attempts, including expected refusals; internal
startup probes/action dispatches are excluded. Automated catalog integrity scans
may read legacy pinned C++ evidence and are maintenance, not operator archaeology.
Every counted lookup is indexed in `operator-lookups.json`.

| Layer | Whole task | Source lookups during main live validation |
| --- | ---: | ---: |
| Runtime query | 77 | See indexed observation artifacts |
| Exact active-context Lua/XML | 4 | 4 |
| Shipped/VP Lua example | 32 | 0 |
| External implementation | 11 | 0 |
| Lua binding | 0 | 0 |
| C++ implementation | 0 | 0 |

Most source work built the requested helpers/context reference. Avoidable guessed
paths and extra external context reads are explicitly retained in the ledger.
There were no unnecessary C++ lookups. Founding availability, blocker identity,
city/research legality and CityView close behavior all stopped above DLL archaeology.

## Remaining practical gaps

Arbitrary-unit action enumeration without selection is not established; group
selection can affect `Game.CanHandleAction`. Follow-up/target metadata is partial,
not a generic target-validity query. Notifications/choices and targets still use
operation-specific recipes. Native assertion text is not always retained by the
existing relay. Return-to-menu/save-load holds are unchanged. No Lua 5.1 compiler
is installed; actual live execution validates the exercised templates.

Final checks: 38 mocked helper tests passed; catalog/context/source-path validator
passed (74 recipes, 64 Lua templates); all three skill validators passed.
These static checks do not replace the runtime evidence above. See
`operator-static.json`. One existing test was corrected to require evidence for
recorded setup runtime status rather than require every setup to be forever untested.
