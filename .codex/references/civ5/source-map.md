# Civ V / Vox Populi runtime source map

The **civ5-live runtime/research profile** pins VP 5.4.8 to
`7307aefdf985a4f401a7996a896283557b896e2b` (`5.4.8 Release`). This map defines
its approved search roots, not the repository/baseline for unrelated work.
Task-selected source remains primary under `~/.codex/AGENTS.md`. The baseline,
game/SDK and external inputs are read-only unless explicitly targeted.
Unresolved `dirty-wip` source checkouts, recovery directories and other worktrees
are outside this profile; do not recursively search the workspace.

Known operations run directly through
`~/civ5/projects/civ5-live/civ5_live.py`. Use [lookup.md](lookup.md) only for
relevant escalation searches. Runtime sequencing belongs to `$vp-live-test` /
`$civ5-runtime-control`, unresolved contracts to `$civ5-lua-research`.

## Authority by question

- **Current state/legality:** running engine or verified live helper. Source and
  static capability data do not prove current legality.
- **VP gameplay/DLL contracts:** pinned VP source for this profile. Bindings and
  registration establish Lua exposure; LuaCATS is only an index. Prebuilt DBs
  need task-relevant freshness checks and are not certified complete VP 5.4.8 builds.
- **Executable-owned frontend APIs:** shipped Firaxis Lua/XML and applicable SDK
  usage, with live verification where implementation is unavailable. A missing
  VP binding does not disprove executable-owned exposure.
- **Active UI:** source shows intended overrides; installed files show what is
  present; runtime capability/visibility establishes the active context. Base,
  expansion, VPUI and EUI may differ.
- **Tool behavior:** civ5-live and relay code/catalogs own their contracts, not
  VP gameplay semantics. External examples remain pattern evidence only.

## Approved roots

| Root | Authority / useful targets | When to search / limits |
|---|---|---|
| `~/civ5/baseline/vox-populi/5.4.8/` | Current VP 5.4.8 gameplay, exposed DLL APIs, SQL/XML and VP UI. `CvGameCoreDLL_Expansion2/Lua/CvLua*.cpp`, corresponding C++ objects, `(1) Community Patch`, `(2) Vox Populi`, `VPUI`, `UI_bc1`, `(3a) VP - EUI Compatibility Files`, modinfo activation order | First for VP methods/semantics/data provenance. Not implementation authority for closed executable frontend APIs. |
| `~/civ5/game/Sid Meier's Civilization V/` | Shipped UI/callback usage. `Assets/UI/FrontEnd`, `Assets/UI/FrontEnd/Modding`, `Assets/UI/InGame/Menus`, `Assets/DLC/Expansion*`, `Assets/DLC/VPUI`, `Assets/DLC/UI_bc1`, `Assets/Gameplay/XML` | First for menus, saves, executable-owned API usage, frontend XML control IDs. Installed VP/EUI content can differ from current checkout; source/running version must be identified. Do not modify game files for research. |
| `~/civ5/game/Sid Meier's Civilization V SDK/` | Official SDK distribution. `ModBuddy/Help/Civ5LuaAPI.html`, `FireTuner2/FireTuner2.exe`, ModBuddy/WorldBuilder examples | API/tooling discovery when shipped call sites need context. API reference may predate current VP. Tool binaries are not source proof of a protocol or implementation. |
| `~/.codex/vp_references/Civ5DebugDatabase.db` | Fast effective gameplay schema/rows from a prebuilt snapshot; tables include Technologies, Buildings, CustomModOptions | Read-only ID/type/schema/value queries; validate freshness against current definitions before relying on exact values. Snapshot ID is not a runtime ID guarantee. |
| `~/.codex/vp_references/Localization-Merged.db` | Merged language tables and resolved text | Read-only schema/key/placeholder checks. Not gameplay or version authority. |
| `~/.codex/vp_references/VP_Modding_Guide.txt` | Historical conceptual/search map | Search a relevant term/section; never read the whole guide as a prerequisite. Current source wins. Keep this single original, do not copy it into skills. |
| `~/civ5/projects/civ5-live/` | Current Civ V runtime automation/operator project. `civ5_live.py`, `recipes.json`, `lua/`, `ui-contexts.json`, `docs/`, `validation/`, tests and maintenance validation. | First for known runtime recipes, runner behavior, recipe metadata and recorded runtime evidence. Not authoritative for VP gameplay/API implementation; escalate to current source when required. |
| `~/civ5/projects/vp-test-relay/` | Current local authenticated HTTP contract, native FireTuner transport, fixed lifecycle and whitelisted log behavior. `vp_test_relay.py`, `firetuner_client.py`, `game_lifecycle.py`, `vp-live-test`, tests | First for actual local helper limitations, error shapes, connection/readiness, source budget and shutdown. Not VP gameplay API authority. |
| `~/civ5/external/tooling/civ5-automation/` | Legacy/reference Civ V automation and autoplay patterns. Read-only upstream reference; not part of the current runtime stack. | Search only when historical autoplay, pywinauto, modpack, or log-harvesting patterns are specifically relevant. Never execute current runtime workflows from it and do not modify it. |
| `~/civ5/external/tooling/vox-deorum/` | Tool ergonomics and bridge/agent examples. `mcp-server/src/tools/abstract`, `tools/actions`, `bridge-service` | Patterns only; fork/agent APIs and generated enum knowledge are not current VP authority. Do not use its DLL fork as the current VP implementation. |
| `~/civ5/external/tooling/civ-v-linux-mcp/` | `harness/tuner.py`, `harness/action_lock.py`, `harness/mcp_tools/front_end.py` | FireTuner framing, query shaping, scoped action guards, context lifecycle patterns. Linux sockets/shim, hotseat and gameplay assumptions require independent source/runtime validation. |
| `~/civ5/external/tooling/civ5-mcp/` | `bridge/src/Civ5MCP_GameState.lua`, `server/civ5_mcp_server.py` | Versioned session/turn snapshots and bounded query ideas. Its mod/SQLite bridge is not our transport or current VP source. |
| `~/civ5/external/tooling/Verns-Civ5-VP-Toolkit/` | `autoplay/runner/game_controller.py`, `state.py`, `heartbeat.py`, relevant runner tests | Progress observations, explicit lifecycle states and outcome artifacts. Do not import its deployment, process-tree killing, patched files or log harvesting into the hardened relay workflow. |
| `~/civ5/external/tooling/universal-modder/` | `skills/share-field-notes/SKILL.md`, `skills/game-automation/SKILL.md`, `knowledge/` | Methodology only: short indexed recipes, exact versions, evidence and causal gotchas. No dependency installation or adoption of its general Windows shell/process/GUI access. |
| `~/civ5/external/mods/InGame Editor+ (v 46)/` | Additional scenario-setup implementation patterns: `Panels/IGE_UnitsPanel.lua`, `IGE_CitiesPanel.lua`, `IGE_TechsPanel.lua`, `IGE_API_Terrain.lua` | Pattern/reference evidence only; current VP 5.4.8 bindings and C++ win. Not required at runtime. Extract small explicit-target recipes; do not import its UI/controllers, active-player switching, religious-unit purchase hacks or assume undo restores all effects. |
| `~/civ5/dirty-wip/crashlogs/` | Matching 25 October crashes.log and minidump. Read-only evidence exception within `dirty-wip`, not an approved source checkout. | Runtime crash evidence only, not gameplay/API authority. Match timestamp/build; do not substitute the older crash-log copy inside the game-tree mirror. |

`~/civ5/projects/civ5-live/corpus.json` is the machine-checkable root/revision
index; `recipes.json` records per-operation source symbols and evidence.
Public evidence terminology and catalog-provenance mapping are owned by
`~/.codex/AGENTS.md`.
