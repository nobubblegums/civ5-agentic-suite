# Runtime interruption: 25 October 2026, 04:10:14 local

**Assessment:** the run was interrupted by an access violation during return
to frontend and VP UI/database rebuilding. Severe lower-2GB address-space
pressure is confirmed and is a plausible contributor. Neither simple
allocation failure nor a FireTuner/callback defect is established. There is
one observed incident, not a reproducible sequence yet.

## Matching evidence

- Current crash log (`~/work/vp/crashlogs/crashes.log:295`, external evidence), supplied
  under the user's subsequently approved `~/work/vp/crashlogs/` path.
- Matching minidump (`~/work/vp/crashlogs/CvMiniDump_20261025_041014_5.4.8-0-g3dc5bea6e_Release.dmp`, external evidence),
  1,543,101 bytes. The actual filename contains `5.4.8-0-`, not `5.4.8.0-`.
- [Parsed dump metadata](crash-metadata.json): header/stream directory,
  exception/context, module records, process times, build comment and the
  captured fault instruction. Standard-library parsing and `objdump` of
  captured instruction bytes; no Windows process or memory access.
- [Preceding Lua log](crash-preceding-lua.log),
  [Database log additions](crash-preceding-database.log), and
  [XML log additions](crash-preceding-xml.log), read through the whitelisted
  relay endpoints. The XML slice was empty. Original cursor/reset metadata is
  in [the runtime record](runtime-validation.json).

The first game-tree crash-log copy examined was stale through 18 October and
was not used as evidence for this incident. No unrelated worktree or stale
VP source checkout was inspected.

## What was happening

The last acknowledged mutating operation was the source-defined GameMenu
return sequence: queue GameMenu if hidden, call `OnMainMenu()`, then `OnYes()`.
The latter branches to `Events.ExitToMainMenu()` after OnMainMenu sets its
private flag. This is separate from ExitConfirm.OnYes, which exits the process.

| Civ V log time | Observation |
|---|---|
| 618233.046 | Valid unpaused VP InGame snapshot, turn 0, player 0, restored gold 0 |
| 618391.515 | GameMenu capability/visibility probe replied true |
| 618391.562 | Return-to-menu command acknowledged `requested=true` |
| 618391.687 | `InGame: Shutting down InGame.lua` |
| 618392.968 | EUI context shutdown |
| 618393.218–618394.406 | VP API context release/recreation; LoadMenu, SelectCivilization and GameSetupScreen repopulate VP libraries/GameInfoTypes |
| 618395.109 | Database reports duplicate ArtDefine_StrategicView key during an INSERT |

These game-log times are relative engine timestamps, not wall-clock times.
There is no reliable one-to-one UTC anchor for each individual line.
The matching crash log records 04:10:14; the dump header records
03:10:18 UTC, four seconds later during dump capture.

Frontend states were briefly observed, so the first script initially marked
the return complete. That result has been corrected to **INTERRUPTED**: it
did not establish a stable usable frontend. The next full startup attempt
timed out while looking for the EULA/Mods-open context. Its action trace is
empty: **no subsequent Mods-open mutation, Next, Start, or new game generation
was dispatched in that attempt**.

The earlier gold test completed `0 → 17 → 0`, checked exact hundredths, and
was followed by successful queries. No turn was advanced. The crash occurred
later in session teardown/reinitialization, not while executing those gold
operations.

## Native fault and memory state

`crashes.log` and the dump agree on:

- Build: `Release-5.4.8-0-g3dc5bea6e Clean`, RELEASE, Win32/x86. The dump comment
  dates the DLL build to 16 October 2026. The local source profile is the
  separately recorded 5.4.8 commit `7307aef…`; binary/source commit identity
  has not been established merely from matching release names.
- Fault: `0xc0000005`, **read** of `0x294ddabe`.
- Faulting module: `CvGameDatabaseWin32Final Release.dll`, base `0x717f0000`.
- Actual exception instruction: `0x7183a2ea`, module **RVA `0x4a2ea`**.
  The log's `Location (in file)` value is `0x496ea`; current crash-handler
  source subtracts `0xc00` when formatting that field. Do not use the file
  offset as the symbol RVA.
- Captured instruction: `cmp BYTE PTR [edi+0x2],0x0`, with
  `EDI=0x294ddabc`. This exactly explains the non-null invalid read target.
  It is not a direct null-pointer dereference or a caught `std::bad_alloc`.
- Process created at 02:58:17 UTC; dump timestamp at 03:10:18 UTC: about
  **12 minutes** of process lifetime. The process had loaded a VP game and
  was returning to frontend, rather than executing in a fresh cold frontend.

The full log contains call-site-checked **return-address candidates**:
GameDatabase RVAs `0x4d679`, `0x4d6fa`, `0x4de24`, `0x5854e`, `0x6412`,
then `CivilizationV_DX11.exe+0x3665ff`, followed by ntdll/graphics candidates.
Current crash-handler source (`~/work/vp/vp-5_4_8/CvGameCoreDLL_Expansion2/CvGlobals.cpp:2593`, external evidence)
describes this as a raw call-site-validated stack scan, not a complete symbolic
unwind. The dump identifies private Firaxis PDB names, but those PDBs are not
available here; exact GameDatabase function names are unresolved.

| Virtual address space | Committed KiB | Reserved KiB | Free KiB | Largest free block KiB |
|---|---:|---:|---:|---:|
| Below 2 GB | 1,808,140 | 257,496 | **31,452** | **5,376** |
| Total | 2,082,852 | 449,508 | 1,661,816 | 1,581,120 |

That is **30.7 MiB free below 2 GB**, with only **5.25 MiB contiguous**, despite
about 1.58 GiB free across the larger address range. This is severe lower
address-space constraint/fragmentation, not evidence that physical RAM or
the entire 4GB range was exhausted.

Current classifier source (`~/work/vp/vp-5_4_8/CvGameCoreDLL_Expansion2/CvGlobals.cpp:2829`, external evidence)
sets its low-address-space flag when the largest Sub2G free block is below
16 MiB. The warning is a heuristic reported alongside the actual AV kind.
It does not prove which allocation, if any, failed. This dump has no
MemoryInfoList stream, so its metadata cannot establish the invalid target's
mapping/protection or reconstruct fragmentation over time. A stale/corrupted
pointer, an allocation failure handled incorrectly, or another database
engine defect remain possible.

## Other log diagnostics

- `VPUI_loader.lua` File Error/Runtime Error appears during frontend context
  rebuilding. The same pattern also appeared earlier during successful mod
  activation; it is not unique evidence of the crash cause.
- The duplicate ArtDefine_StrategicView INSERT error is the last database
  diagnostic near the crash. The same diagnostic occurred before earlier
  successful startup, so adjacency alone does not establish causation.
- `Natural_Wonder_Placement` missing column `Type` was logged at 618110.031,
  well before the return/crash. It is retained as an observed setup diagnostic,
  not conflated with the faulting operation.

## Disposition and the next discriminating test

No automatic reproduction loop or infrastructure change was attempted.
`frontend.return-menu` is retained as a source-established candidate with
runtime status **INTERRUPTED**, and automatic recipe dispatch is held for
research pending isolated verification. This is a validation hold, not a
conclusion that FireTuner caused the AV. Save loading also remains a
source-only candidate. The established fixed process restart path remains
the known lifecycle mechanism.

To distinguish a general memory-pressure failure from this particular
sequence, a later authorized test should start a **fresh process for each
trial**, use the same CP/VP/EUI 5.4.8 set and same game/save, and compare one
semantic return-to-menu with a human's ordinary menu confirmation. Capture
the same logs and dump if either fails. Do not infer reproducibility from
repeating into an already pressure-constrained process, and do not change
FireTuner, the DLL, mods or memory settings as part of that comparison.
