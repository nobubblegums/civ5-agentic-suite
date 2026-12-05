# Targeted Civ V / VP lookup

These examples describe the current `civ5-live` profile. For another task, use
its selected repository/baseline and relevant approved research roots; this
profile does not select that task's implementation authority.

Use only the relevant search below. A cataloged operation goes directly to
`~/civ5/projects/civ5-live/civ5_live.py`; maintenance validation is separate
from ordinary execution. All roots are explicitly approved in
[source-map.md](source-map.md).

```bash
VP_SRC="$HOME/civ5/baseline/vox-populi/5.4.8"
CIV5_SRC="$HOME/civ5/game/Sid Meier's Civilization V"
SDK_SRC="$HOME/civ5/game/Sid Meier's Civilization V SDK"
```

## Operator lookup before source research

Use a verified recipe, then query the running game. `unit.actions` describes
UI selection; `research.available`, `city.constructible` and `city.trainable`
ask native legality. For a visible screen use `states`, `ui.selection` and
`context-info NAME`, then inspect only that context's Lua/XML and callback.
The examples below are escalation aids, not prerequisites for live operation.

## VP binding → registration → semantics (escalation)

```bash
# Substitute the method, then open a small surrounding range.
rg -n 'Method\(GetGold\)|CvLuaPlayer::lGetGold' "$VP_SRC/CvGameCoreDLL_Expansion2/Lua/CvLuaPlayer.cpp"
rg -n 'CvLuaPlayer::lPushResearch|Method\(PushResearch\)' "$VP_SRC/CvGameCoreDLL_Expansion2/Lua/CvLuaPlayer.cpp"
rg -n 'CvPlayer::pushResearch|CvPlayer::getQueuePosition' "$VP_SRC/CvGameCoreDLL_Expansion2/CvPlayer.cpp"
rg -n 'CvTreasury::(SetGold|ChangeGold|GetGold)' "$VP_SRC/CvGameCoreDLL_Expansion2/CvTreasury.cpp"
rg -n 'BasicLuaMethod|RegisterMethods' "$VP_SRC/CvGameCoreDLL_Expansion2/Lua/CvLuaPlayer.cpp" "$VP_SRC/CvGameCoreDLLUtil/include/CvLuaMethodWrapper.h"
```

Check dot/colon conventions, arguments/defaults, return count and actual stack
values. An existing C++ method or LuaCATS annotation does not prove exposure.
Queue writes and API returns can differ: current City.PushOrder pushes no new
result despite returning a count, so recipes ignore that result and reread.
Research queue positions start at 1; city queue indices start at 0.

## Executable-owned usage, frontend callbacks and XML

```bash
rg -n -g '*.lua' 'PreGame\.(SetLoadFileName|GetMapScript|SetPersistSettings)' "$CIV5_SRC/Assets/UI/FrontEnd" "$CIV5_SRC/Assets/DLC"
rg -n -g '*.lua' 'Events\.PlayerChoseToLoadGame|UI\.ExitGame\(' "$CIV5_SRC/Assets/UI"
rg -n 'OnNextButtonClicked|ActivateEnabledMods|RegisterCallback' "$CIV5_SRC/Assets/UI/FrontEnd/Modding/ModsBrowser.lua"
rg -n 'LuaContext|ID="ModdingGameSetupScreen"|LoadGameScreen' "$CIV5_SRC/Assets/UI/FrontEnd/Modding/ModsSinglePlayer.xml"
rg -n -g '*.lua' 'SerialEventStartGame|SequenceGameInitComplete|LoadScreenClose' "$VP_SRC/VPUI" "$VP_SRC/UI_bc1" "$CIV5_SRC/Assets/UI/FrontEnd"
rg -n 'SetSelected|SetupFileButtonList|SaveFileList|OnStartButton|CanLoadSavedGame' "$CIV5_SRC/Assets/UI/FrontEnd/LoadMenu.lua"
rg -n 'OnMainMenu|OnYes|ExitToMainMenu' "$CIV5_SRC/Assets/UI/InGame/Menus/GameMenu.lua"
rg -n 'SetLoadFileName|SaveFileList|PushOrder' "$SDK_SRC/ModBuddy/Help/Civ5LuaAPI.html"
```

Follow the exact button registration into its callback and its parent XML
control ID. A filename, root Context Name and parent LuaContext ID can differ.
EUI callbacks may be local/anonymous: use a named callback where available;
otherwise retain only the short source-defined body in the recipe. Do not
invent a callback name or assume a numeric FireTuner ID survives a reload.

## Events and SQL/XML provenance

```bash
rg -n 'PlayerDoTurn|GAMEEVENTINVOKE_HOOK|LuaSupport::CallHook' "$VP_SRC/CvGameCoreDLL_Expansion2/CvPlayer.cpp"
rg -n -g '*.lua' 'Events\.SequenceGameInitComplete|GameEvents\.PlayerDoTurn' "$VP_SRC/VPUI" "$VP_SRC/(1) Community Patch"
rg -n -g '*.sql' -g '*.xml' 'BUILDING_MONUMENT|TECH_POTTERY' "$VP_SRC/(1) Community Patch" "$VP_SRC/(2) Vox Populi"
rg -n 'UpdateDatabase|UpdateText|OnModActivated|EntryPoint' "$VP_SRC/(2) Vox Populi/(2) Vox Populi (v 17).modinfo"
```

For events distinguish producer, registration, arguments, synchronous result
contract and UI context lifetime. For data follow later overrides and modinfo
activation order; use `$vp-db-validation` when effective values matter.

## Read-only DB and selective historical guide queries

```bash
sqlite3 -readonly "$HOME/.codex/vp_references/Civ5DebugDatabase.db" '.schema Technologies'
sqlite3 -readonly "$HOME/.codex/vp_references/Civ5DebugDatabase.db" "SELECT ID,Type,Cost FROM Technologies WHERE Type='TECH_POTTERY';"
sqlite3 -readonly "$HOME/.codex/vp_references/Localization-Merged.db" "SELECT name FROM sqlite_master WHERE type='table' AND lower(name)='language_en_us';"
# Once the language table/schema is confirmed:
sqlite3 -readonly "$HOME/.codex/vp_references/Localization-Merged.db" "SELECT Tag,Text FROM Language_EN_US WHERE Tag='TXT_KEY_TECH_POTTERY_TITLE';"
rg -n 'CacheResults|Lua|GameEvents' "$HOME/.codex/vp_references/VP_Modding_Guide.txt"
```

Read only the relevant guide section. Snapshot IDs/costs are reference data,
not proof of the current runtime DB or source revision. Do not modify or copy
the original guide/snapshots into the project; transformation tests belong in
temporary copies under `$vp-db-validation`.
