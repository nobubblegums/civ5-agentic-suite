# Civ V / VP durable runtime knowledge layer

## Delivered structure

- [Source map](../../../../.codex/references/civ5/source-map.md) records each
  approved corpus root, its authority/limits, targeted search entry points,
  workflow routing and selectively retained external ideas.
- [Lookup guide](../../../../.codex/references/civ5/lookup.md) supplies scoped
  binding/registration/C++, shipped UI/XML, event, save/start, SQL provenance,
  read-only DB and selective historical-guide queries.
- [Recipe index](../recipes.json), [corpus index](../corpus.json),
  [runner](../civ5_live.py), `live/lua/` and [instructions](../README.md) form
  the executable project layer. The original guide and DBs were not copied.
- [Menu/save findings](../docs/MENU-AND-SAVES.md) retain the exact source-defined
  normal-map modded startup, Begin/Continue, return-menu and local-save routes.
- [Crash analysis](crash-analysis.md), [parsed dump metadata](crash-metadata.json)
  and [runtime observations](runtime-validation.json) preserve the actual
  outcome and limitations of this session.

The authoritative VP checkout was clean before and after: 5.4.8 at
`7307aefdf985a4f401a7996a896283557b896e2b`. The stale 5.4.6 checkout and all
unapproved worktrees/recovery/audit/experiment directories were ignored.
Only the explicitly approved corpus was inspected; `~/work/vp/crashlogs/` was
added when the user supplied that specific incident-artifact path.

## Skills

Three workflow skills are installed:

- [vp-live-test](../../../../.codex/skills/vp-live-test/SKILL.md): known gameplay
  recipes, readiness, controlled setup/mutation, independent checks, logs,
  restoration and honest runtime evidence.
- [civ5-lua-research](../../../../.codex/skills/civ5-lua-research/SKILL.md): one
  unknown capability, correct source ownership, minimal live probe, then a
  reusable recipe. It is not a mandatory audit before known actions.
- [civ5-runtime-control](../../../../.codex/skills/civ5-runtime-control/SKILL.md):
  fixed lifecycle, one relay connection, dynamic contexts and semantic menus.

There was no existing vp-live-test skill on disk to preserve; earlier useful
material was recovered from the approved relay README and rechecked in current
VP/shipped source. No fourth skill or per-operation skills were created.

Focused existing-skill updates correct the historical-guide location in
vp-audit, the two actual shared DB paths/read-only examples in vp-db-validation,
and the runtime handoff in vp-final-verification. Their broader workflows
remain intact. vp-upstream-change and vp-modmod were inspected and retained;
the new skills route to them rather than duplicating implementation or mod
packaging work. Root AGENTS.md was read and not modified.

## Operations and implementation boundaries

The index contains 34 recipes, including 25 small Lua templates, across reads,
exact Type resolution, treasury roundtrip, research/production queues,
turn dispatch/wait, identity, fixed lifecycle, context discovery, installed/
selected/activated mod checks, modded startup and provisional save/menu work.
Evidence uses file paths plus source symbols, not brittle line-only pointers.

The runner uses only standard-library authenticated HTTP to the existing
discovered Windows host on port 8765. It loads the established WSL token file,
disables proxies/redirects, requires backend firetuner and never creates a tuner
socket. No executable/PID/path/command/URL is accepted by lifecycle requests.
No Windows filesystem/process/network surface was added. The relay, bridge,
VP/Civ V source, installed binaries, firewall and networking were not modified.
No Universal Modder dependencies or external frameworks were installed.

The recipe work preserved several non-obvious semantics:

- Source registration and implementation determine exposed APIs; runtime
  profile is checked before trusting current-source assumptions.
- Selected mods and activated mods are checked independently before Start.
  The initial attempt discovered no mods were enabled. After the user's
  correction, only CP, VP and EUI Compatibility 5.4.8 were explicitly enabled
  through the game's own callback; optional tools and IPC Enabler stayed off.
- Real Mods Next activates mods and restores UI. Activation requests have a
  longer bound; uncertain transitions are observed and resumed, never replayed.
- InGame appears before all load gates finish. The normal visible Begin
  button and the load-complete pause must be observed before its callback.
- Treasury is stored in hundredths. SetGold clears fractions, while positive
  ChangeGold updates income history. Exact reversible tests therefore use
  guarded SetGold on whole balances and reject fractional originals.
- Research and building Type names resolve in the running DB; writes perform
  separate queue reads. Queue indices/default flags follow current bindings.
- Source-only save loading and the interrupted return-menu candidate are held
  for research and cannot be dispatched as normal verified operations.

## Selective external findings

Only high-value methodology was retained: Vox Deorum's typed action/result and
source-turn guards; the Linux harness's transport/domain separation and short
operation locks; Civ5 MCP's session/turn snapshot identity; Vern's explicit
progress/lifecycle observations; Universal Modder's indexed, versioned field
notes with evidence and causal gotchas. Their APIs, transports, process tools,
shims, multiplayer layers and deployment assumptions were not imported.

## Runtime result

Runtime version evidence now includes actual active CP/VP/EUI Teasers for
5.4.8, a working VP-only method, DLL GUID and the crash artifact's exact stamp
`Release-5.4.8-0-g3dc5bea6e Clean`. This is more precise than the numeric mod
versions, but is not proof that the installed binary was built from the
separate clean source checkout's `7307aef…` revision.

Observed through the FireTuner backend without fallback:

- Frontend state enumeration, fixed restart and later frontend rediscovery.
- Actual selected/installed mod metadata and explicit standard-trio selection.
- Modded menu stages to InGame, with an explicit resume after activation timeout.
- Corrected normal Begin gate, yielding InGame 244, active human player 0,
  alive=true, no cities, turn 0, unpaused.
- Scalar turn 0; keyed/nested state; gold 0; current research -1 and empty queue;
  safe Type resolution of the example TECH_POTTERY to runtime ID 1.
- Gold 0 → 17 → 0, with independently observed hundredths 0 → 1700 → 0.
- Deliberate native LUA_EXECUTION_ERROR, immediately followed by successful
  turn queries on the same session.
- Incremental whitelisted Lua/connection logs. The harmless-test slice showed
  no unexpected new error; earlier startup diagnostics are separately retained.

Known recipes were executed directly. Source research resumed only for a real
new capability or discrepancy: missing mod activation, precision/history
semantics, load readiness and the subsequent native crash.

A final full workflow repeat was **INTERRUPTED** during return to frontend by
the user-reported/current-artifact database-module AV. It did not reach a new
Start action. That does not establish a FireTuner cause. The matching log
reports 30.7 MiB free below 2GB with a largest block of 5.25 MiB; the dump
confirms a non-null invalid read. See the incident analysis for the exact
timeline and uncertainty. Further live mutations stopped; no crash loop ran.

Catalog status is intentionally granular: 21 RUNTIME_TESTED entries, 11
NOT_TESTED, one PARTIAL_RUNTIME_TESTED startup workflow and one INTERRUPTED
return-menu candidate. Successful individual stages are not silently promoted
to a full final single-command acceptance.

## Save/load findings and remaining gaps

The shipped local single-player route is exact: open LoadGameScreen from
ModsSinglePlayer; enumerate its UI-owned g_FileList; call SetSelected(index)
to run header/mod compatibility checks; confirm Start enabled; invoke
OnStartButton(), which raises PlayerChoseToLoadGame(file). The multiplayer
SetLoadFileName branch is not substituted. Slot plus display-name matching
guards against a changed list and accepts no arbitrary Windows path.

No save was loaded or deleted. A deliberately chosen compatible save, actual
LoadMenu labels/filter behavior, post-load identity and context teardown still
need runtime verification. The return-to-menu candidate needs an isolated
fresh-process test/control after the memory-pressure interruption. The full
corrected startup command and the three skills still need the intended fresh
Codex-session acceptance. Research queue mutation, city production mutation
and end-turn recipes were source/static checked but not exercised in this run.
The DB snapshots' complete 5.4.8 freshness was not certified.

## Validation and Git state

The installed skills' frontmatter validator, referenced-path/source-symbol,
approved-root, stale-checkout, link and real FireTuner wrapped-source-size
checks pass. Helper tests cover authentication, direct fixed requests, context
selection/ambiguity, observed queue effects, restoration under failures,
empty-mod rejection, load-gate readiness, no action replay and research-only
dispatch prevention. Results are in [static-validation.json](static-validation.json).

No Lua 5.1 compiler was available: syntax execution is established only for
the templates actually exercised in Civ V. The remaining templates retain
their lower validation status. No DLL compilation was attempted or implied.

Project changes are the parent README plus the new live/ tooling/reference
directory. Shared skills/references live only in their explicitly authorized
user locations. No files were staged, committed or pushed; current VP and
the game-source corpus were not changed.
