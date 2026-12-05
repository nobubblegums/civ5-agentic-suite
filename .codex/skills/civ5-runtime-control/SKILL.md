---
name: civ5-runtime-control
description: Control Civ V lifecycle and frontend through the existing trusted Windows relay and source-backed FireTuner recipes. Use for start/stop/restart, context discovery, modded game startup, load/menu transitions and recovery after process restart.
---

# Civ V lifecycle and frontend

Use the fixed relay capabilities and recorded recipes at
`~/civ5/projects/civ5-live/`. See
[source-map.md](../../references/civ5/source-map.md) when source authority is
unclear; only its approved roots may be searched. Do not search the workspace
or rediscover already-recorded menu steps during execution.

```bash
LIVE="$HOME/civ5/projects/civ5-live/civ5_live.py"
python3 "$LIVE" health --compact
python3 "$LIVE" game status
python3 "$LIVE" game start
python3 "$LIVE" states
python3 "$LIVE" start-modded --timeout 120
python3 "$LIVE" run identity
```

These commands are a syntax reference, not a checklist. Check compact health;
attach when usable InGame exists, otherwise call authorized `start-modded`
immediately when FireTuner is connected/session-ready. Use full `health` for
diagnostic detail.

For an existing visible UI operation, follow this hierarchy:

1. Existing verified HUMAN_SEMANTIC recipe for the normal operation.
2. Active/relevant FireTuner context.
3. That context's exact paired Lua/XML.
4. The same registered Lua callback used by its control, when safely callable.
5. The semantic event/function/game call used by that callback.
6. A lower-level gameplay/API operation.
7. Synthetic mouse/keyboard input only as a last resort.

Runtime-tested instrumentation is not preferred merely because it is verified;
check `action_semantics` separately from `execution_policy` when the route is
uncertain. Follow the normal human/UI semantic path; physical mouse clicks are
not a requirement. Do not build a generic fake-click framework. If a callback depends
on Void1/Void2, selection, popup state, target/interface mode or other control/
context state, preserve that context or use its underlying semantic operation
instead of blindly calling it. Research unresolved API contracts through
`$civ5-lua-research`; bindings/C++ are not the starting point for a missing recipe.

`context-info CityView` (or another current name) retains the paired Lua/XML
index in `civ5-live/ui-contexts.json`, with controls/callbacks and semantic actions.
It is static metadata, not evidence of visibility; resolve current states and
capabilities. CityView's ReturnToMapButton uses
`Events.SerialEventExitCityScreen()` (`city.exit`); independently verify
`ui.selection.city_screen=false`.

Finish active runtime work before documenting new capabilities. A minimal
safe probe plus an independent observation is enough to proceed when the
contract is clear. Record the gap and harden afterward; use
`$civ5-lua-research` only if this runtime/context-first path cannot answer safely.

The helper automatically loads the existing WSL token file when the environment
override is absent. Health must show backend `firetuner`; never use VD/custom
IPC fallback. TCP/session connection, frontend availability and default InGame
availability are separate facts. A connected frontend with no InGame is valid.

Use `game start|stop|restart` only for the user's requested lifecycle work.
Requests are bodyless. All executable/Steam/install/process identity details
remain in trusted Windows relay code/config. There are no caller-supplied
paths, arguments, PIDs, process names or shell commands. State discovery/menu
operations share the one relay-owned FireTuner worker; never start a second
probe/client or connect directly to 4318.

After start/restart, poll states through that same relay until usable frontend
contexts appear. A launch acknowledgement is not readiness. State IDs change
on unload/reload; exact duplicate names need explicit current IDs or the
recipe's capability/visibility disambiguation. Lua errors are structured;
ambient O/L traffic belongs to the relay client, not a new parser in a skill.

For currently selected mods, use `start-modded` immediately. It follows the
recorded EULA → ModsBrowser → ModsMenu → Single Player → modded setup → normal
Start route, activating the current enabled mods through the real Next handler.
It refreshes IDs, observes each transition and completes only the normal visible
Begin/Continue load gate. It then requires an unpaused InGame snapshot.
It checks the expected CP/VP Teasers in both selected and activated lists,
stopping before Next/Start on a mismatch. A successful `start-modded` therefore
already establishes the selection/activation checks needed for that startup;
after InGame loads, use `identity` to record the content actually running.
Do not repeat `frontend.selection` / `frontend.active-mods` or reopen frontend
state solely to revalidate that startup.
Selection is separate when the user explicitly requests changing enabled mods:
use `frontend.installed` and the recorded `frontend.enable-mod` callback, then
independently read `frontend.selection`.
For an uncertain activation response, inspect the visible next stage and use
`start-modded --resume-from frontend.mods-single` only when that stage matches;
do not re-run completed actions.
Do not probe frontend selection/state merely to rediscover a normal starting
screen before an otherwise authorized `start-modded` call. Use frontend/state
diagnostics when startup itself cannot resolve the current stage or reports an
uncertain/error state.
Do not toggle mods implicitly, rewrite setup, retry Start, or use mouse/keyboard
automation to compensate for an unexplained failure.

Read `~/civ5/projects/civ5-live/docs/MENU-AND-SAVES.md` only for save/menu work.
Return-to-menu remains research-only after an unresolved native crash. Local
save loading is also a source-only candidate blocked from normal dispatch.
Consult `~/civ5/projects/civ5-live/validation/crash-analysis.md` only when
investigating that incident; match artifact timestamp/build and do not
automatically reproduce the crash.
Use only the UI's own current save list/slot/name and compatibility
checks. Do not invent paths or substitute the multiplayer loading branch.
Returning to menu can discard unsaved progress and requires that authorization.

Stop/restart already handle source-verified ExitConfirm.OnYes through the
existing client. Use lifecycle endpoints rather than reimplementing that
action in WSL. The relay polls process/confirmation rapidly, waits longer
after confirmation, then retains its verified-process fallback. On failure
inspect health, state updates and whitelisted logs; do not modify firewall,
WSL networking, tokens, installed files or unrelated processes.

For an unresolved frontend operation escalate to `$civ5-lua-research`;
record the result in the recipe library after the active test when practical.
For gameplay setup/assertions use `$vp-live-test`. Record actual process/connection/context transitions and
version evidence; label `RUNTIME_TESTED` only for a real completed run.

At task completion, use `$civ5-knowledge-capture` only for newly resolved reusable
contracts missing from durable knowledge; routine known transitions need none.
