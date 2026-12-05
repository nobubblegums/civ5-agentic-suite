# Source-backed frontend routes

Current VP authority is `~/civ5/baseline/vox-populi/5.4.8/`; executable-owned UI evidence is
`~/civ5/game/Sid Meier's Civilization V/`. Referenced paths/symbols are recorded
in `recipes.json`; `validate.py` checks they exist. Read only the operation
being used. Do not search the entire workspace or rediscover known buttons.

## Modded single player with currently selected mods

This route's stages reached InGame with CP/VP/EUI metadata identifying 5.4.8
in this session. Explicit continuation after an activation timeout was required;
the helper now records the actual context IDs, checks selection/activation,
uses a longer activation request budget and supports resuming the observed
next stage. A final full single-command repeat was interrupted during return
to frontend before a new Start action. Its end-to-end acceptance is still open.

| Step | Lua context candidates | Source-defined operation | Observe next |
|---|---|---|---|
| Open selected-mod flow | EULA / ModsEULAScreen | Queue its ContextPtr at `ModsEULAScreen`; current `VPUI/FrontEnd/EULA.lua` show handler invokes `NavigateForward()` | ModsBrowser visible |
| Continue enabled mods | ModsBrowser | `OnNextButtonClicked()` in shipped `Assets/UI/FrontEnd/Modding/ModsBrowser.lua`; activates enabled mods, queues ModsMenu, raises UI restore event | New ModsMenu context visible |
| Single Player | ModsMenu | `OnSinglePlayerClick()` queues `Controls.ModdingSinglePlayer` | ModsSinglePlayer / ModdingSinglePlayer visible |
| Set up game | ModsSinglePlayer (XML Name can be ModsMenu) | Play Map callback queues `Controls.ModdingGameSetupScreen` | Context ID is ModdingGameSetupScreen |
| Normal Start | GameSetupScreen / ModdingGameSetupScreen | Current VP `OnStart()` or EUI's anonymous Start callback | LoadScreen / InGame created |
| Begin/Continue | LoadScreen | After `SequenceGameInitComplete` exposes ActivateButton, invoke `OnActivateButtonClicked()` or the exact EUI callback body | InGame snapshot works, pause_player=-1 |

`start-modded` uses those recorded recipes once each, keeps the mod list as
selected, refreshes state IDs after transitions and polls the next stage.
Selected CP/VP Teasers must match the source profile before activation, and
the activated list must match before Single Player. The initial run exposed
an empty enabled-mod list; starting through a modded setup with no selected
mods still starts an unmodded game. That case is now rejected before Next.
To explicitly select mods, read `frontend.installed`, invoke the recorded
InstalledPanel `EnableMod(id,version)` callback only for the requested set,
then verify `frontend.selection`. No installs, downloads or deletes occur.
It does not accept the EULA on arbitrary vanilla installs, start WorldBuilder
scenarios, alter map/player settings, create a second tuner connection, or
retry a Start request whose outcome is unknown. The normal-map EUI Start
callback is local, so its short source-defined body is retained in the recipe.

Current source paths distinguishing the UI variants:

- VP `VPUI/FrontEnd/EULA.lua` and `VPUI/GameSetup/LoadScreen.lua`.
- VP `(2) Vox Populi/Core Files/Overrides/GameSetupScreen.lua` (`OnStart`).
- VP `UI_bc1/GameSetup/GameSetupScreen.lua` (anonymous Start callback) and
  `UI_bc1/GameSetup/LoadScreen.lua` (local Begin callback).
- Shipped `Assets/UI/FrontEnd/Modding/*.lua` plus matching XML (parent control
  IDs differ from filenames and root Context Names).

## Exit process versus return to frontend

The fixed relay lifecycle implementation owns process shutdown. Shipped
`Assets/UI/FrontEnd/ExitConfirm.lua` subscribes `OnExitGame` to
`Events.UserRequestClose`. Its Yes button invokes `OnYes`, which pops the modal
and calls `UI.ExitGame()`. `ExitConfirm.xml` has root Name `MainMenu`; the relay
uses capability/visibility checks on current IDs. Use `game stop|restart`.

Returning to menu is a different operation. Shipped
`Assets/UI/InGame/Menus/GameMenu.lua` has `OnMainMenu()` set the private
`m_ExitToMain` flag and reveal the confirmation; `OnYes()` then calls
`Events.ExitToMainMenu()` through that branch. Current VP's
`(1) Community Patch/Core Files/Overrides/InGame.lua` demonstrates queuing the
GameMenu at `PopupPriority.InGameMenu`.

`frontend.return-menu` records this exact callback sequence and requires
`discard=true`. It is **SOURCE_VERIFIED, runtime INTERRUPTED** and held for
research: the callback acknowledged and frontend contexts began rebuilding,
then a database-module AV occurred under severe lower-2GB pressure. Causation
is unresolved; see [the incident analysis](../validation/crash-analysis.md).
The runner blocks automatic dispatch pending isolated verification. A transient
frontend state does not prove stable completion. Unsaved progress is lost;
this recipe does not save. Never use ExitConfirm.OnYes to return to menu.

## Local save loading: source-established, runtime pending

From the selected-mod frontend route, stop at ModsSinglePlayer and use its
Load Game callback to queue `Controls.LoadGameScreen` at
`PopupPriority.LoadGameScreen` (`frontend.save-open`). The shipped
`Assets/UI/FrontEnd/LoadMenu.lua` provides the rest:

1. `ShowHideHandler` calls `SetupFileButtonList()`. That calls
   `UI.SaveFileList(g_FileList, g_GameType, g_ShowAutoSaves, true)` and builds
   UI buttons whose void/index selects `SetSelected(index)`.
2. `frontend.saves` reads only that UI-owned list, returning current indices
   and `GetDisplayName(file)` strings. No arbitrary Windows path is accepted.
3. `SetSelected(index)` reads the header and calls `Modding.CanLoadSavedGame`
   plus requirement lookups. It disables Start for incompatible saves.
4. `frontend.save-load` requires both a current slot and its expected display
   name, calls `SetSelected`, checks the resulting Start-button state, then
   calls `OnStartButton()`. For single player the handler raises
   `Events.PlayerChoseToLoadGame(thisLoadFile)`, disables Start and dequeues
   the UI. It does **not** use the multiplayer `PreGame.SetLoadFileName` path.
5. Observe state replacement, wait for normal Begin/Continue availability,
   then check an unpaused InGame snapshot and compare the loaded identity/turn.

Save listing/opening are provisional UI operations. The save-load candidate
is retained for research and blocked from normal dispatch; it is not a
runtime-proven loading operation. Missing evidence:
an available compatible save, the actual FireTuner LoadMenu state label(s),
mod reload/requirements behavior, preserved UI list indices, and an independent
check that the intended save (not merely any game) loaded. Cloud saves and
autosave-filter changes are outside the initial helper. No save was created,
loaded, deleted or read directly from the Windows filesystem in this task.
