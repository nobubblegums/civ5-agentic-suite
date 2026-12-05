# First integrated live verification — 2026-11-16

The core integration **PASS** is `RUNTIME_TESTED` on the actual Civ V session below. Startup needed documented recovery after an executor output-capture mistake. Diplomatic interruption handling remains untested. This was a bounded functional run with no benchmark or turn advancement.

| Capability | Result | Evidence |
|---|---|---|
| Relay / FireTuner | PASS | Escalated health: relay ok, backend firetuner, connected and session-ready. |
| Disposable modded startup | PASS with recovery | Visible ModsMenu observed; documented resume created an unpaused turn-0 game. |
| Dynamic batch / reference propagation | PASS | Four completed steps; steps 2–4 resolved the one-based step-1 reference to unit 1032. |
| Spawn / legal promotion / combined inspection | PASS | Warrior 1032 at (52,29); Shock I absent→present; independent singular and complete-membership reads agreed. |
| Guarded resource adjustment | PASS | Player 0 Paper ID 56 total/used/available 0/0/0→2/0/2 at turn 0. |
| Diplomatic UI operations | PARTIAL — not exercised | No diplomatic interruption naturally occurred. No turns advanced to cause one. |
| Agent workflow | PARTIAL | Batch needed no intermediate decisions; capture mistakes caused avoidable coordinator takeover. |

## Identity and provenance

Original live-run toolkit: clean branch `batch-recipes`, HEAD `82733baf3e423ffa1fcddc308405e69de21f4083`. That run changed only this evidence directory, without changing recipe statuses, source, installed content or saves. The subsequent evidence finalization and classification changes are recorded below.

`baseline.json` step 1 records engine `1.0.3.279 (403694)`, DLL GUID `BF9BF7F0-E078-4D4E-8A3E-84712F85AA2B`, Community Patch v151 and Vox Populi v17 with actual `(5.4.8)` Teasers, EUI compatibility v1 and Envoy Rework v1. Results cover this loaded combination. VP metadata and GUID were observed; an exact DLL build string/hash was not independently read.

Initially only frontend contexts existed, with no InGame to discard. The authorized startup created a fresh disposable game through the current setup. `startup-resume.json` records mods-single → mods-setup → mods-start, normal load-gate completion, and an unpaused snapshot. Baseline and final snapshots show active living human player 0, turn 0, cities 0, gold 0, pause player -1. Scenario helpers enforced their unpaused single-player guards. Initial units: settler 1001, warriors 1002/1003, Shoshone pathfinder 1004. Disposable authority derives from this task and fresh startup lineage, not historical reports.

## Exact execution and assertions

All commands below use `python3 civ5_live.py` in this repository and normal authenticated discovery, without printing tokens. Relay calls after the sandbox failure used `require_escalated`. Coordinator calls redirected stdout/stderr to paired files and were observed completing with exit 0; those exit observations were retained in the execution conversation rather than serialized per command here. Each saved plan contains exact recipe parameters. Ten empty stderr artifacts were removed during finalization after confirming they contained no output; structured stdout results are preserved.

1. `run frontend.active-mods` → `coordinator-active-mods.json`: independently identified the **visible ModsMenu** and activated CP/VP 5.4.8 after uncertain startup.
2. `start-modded --resume-from frontend.mods-single --timeout 120` → `startup-resume.json`: completed the documented recovery route without replaying activation or Start. Original invocation evidence remains in `attempts.json`.
3. `batch validation/integrated-live-2026-11-16/baseline-plan.json` → `baseline.json`: successful identity, snapshot, snapshot.units.
4. `logs lua --cursor-only` → `lua-baseline-cursor.json`: **70647**, reset=false, before scenario reads/writes.
5. `batch .../fixture-plan.json` → `fixture.json`: candidate (54,30) was water and not mutated; warrior 1002 held only Brute Force; Paper ID 56 total/used/available were 0/0/0 at turn 0.
6. `batch .../land-candidates-plan.json` → `land-candidates.json`: (52,29) and (51,30) were land, plot_type=2, terrain=0. Selected unowned, feature/resource/improvement/route-free (52,29). Plot inspection omits occupancy/city flags; spawn's immediate native empty/non-city and compatibility assertions verified those before InitUnit.
7. `batch .../spawn-promote-inspect-plan.json` → `spawn-promote-inspect.json`, adapted from the supplied example with authorized XP setup:
   - Spawn: player=0, type=UNIT_WARRIOR, x=52, y=29. Before unit count 4; returned **1032**. Separate observation matched owner 0, numeric Type 83, position, XP100=0, level=1, moves=120, damage=0.
   - XP: player=0, unit=`$ref(step=1,path=[action,observe,unit])`, xp100=1000, ready=true. Separate observation confirmed XP/readiness on 1032.
   - Promotion: player=0, unit=same-reference, promotion=PROMOTION_SHOCK_1, present=true. Native CanAcquirePromotion guard succeeded; action before=false, separate observed=true. This tests scenario membership assignment, not normal promotion cost/level progression.
   - Inspect: player=0, unit=same-reference, promotions=true. Full Type UNIT_WARRIOR, turn=0, move_denominator=60, membership `{PROMOTION_SHOCK_1:true,PROMOTION_BRUTE_FORCE:true}` on 1032.

   Result: success=true, four completed steps, failed_step=null, error=null. Steps 2–4 retain original references and record resolved_params.unit=1032. Reference step numbers are one-based. Spawn's independent verification completed before propagation. No copied ID entered the dependent plan. The optional singular promotion=false field when no singular promotion parameter was supplied is not the full membership result; the promotions object is.
8. Separately: `run scenario.player.resource.adjust --param player=0 --param resource=RESOURCE_PAPER --param delta=2 --param turn=0 --param expected_total=0 --param expected_used=0 --param disposable=true` → `paper-adjust.json`. Before total/used=0/0; expected and **separately observed** player=0, turn=0, resource ID=56, total=2, used=0, available=2. Reused the helper's separate scenario.player.resource.inspect postcondition. No inverse or automatic restoration attempted.
   The exact CLI arguments above were retained in this report, not a standalone argv/plan artifact. The structured output and Lua journal independently establish the accounting change; they do not reproduce every input guard. Likewise, successful spawn/promotion execution supports passing the existing helper guards, whose individual predicate values were not serialized as separate observations.
9. `batch .../final-plan.json` → `final.json`: snapshot, complete snapshot.units page (more=false), original-warrior promotion read. Five units now exist; only added ID is 1032. Original warrior 1002 remains at (52,30), XP100=0, ready=false, with only Brute Force. The promoted new unit is distinct. No player or turn change occurred.
10. `logs lua --cursor 70647` → `lua-incremental.json`: cursor **75093**, reset=false. Incremental slice contains actions and separate observations, with no Lua errors or stack traces. This does not certify startup or the entire log.
    The retained text is 4,446 UTF-8 bytes, matching the cursor difference; it was independently checked during finalization.

## Errors, recovery and qualitative workflow

- Initial sandbox health failed HOST_DISCOVERY_FAILED with netlink Operation not permitted. Escalated health succeeded: an execution restriction, not demonstrated toolkit failure.
- Delegated executor initially stopped instead of escalating. On continuation it invoked `start-modded --timeout 120`, but retained only r.output and lost the nested exec session ID/exit metadata when the command exceeded its initial yield. The result cannot be reconstructed. No uncertain mutation was replayed.
- Executor then used several diagnostics (health, states, game status, full health); a visible-context frontend.active-mods observation established the supported resume point. Coordinator took over as sole live executor, preserved full exec results, polled returned session IDs, and completed the scenario. Original capture limits remain in attempts.json.
- Resume trace contains two acknowledged frontend.complete-load probes. Trace acknowledgement alone does not establish two Begin/Continue button activations. No second Start or End Turn was sent.
- Two offline guessed-name lookups, snapshot.plots and unit.promotions, returned UNKNOWN_RECIPE. Existing capability table/catalog supplied the correct recipes. These were unnecessary agent decisions, not missing runtime APIs. Child reread contracts already supplied by coordinator. A small toolkit template read reconfirmed guards; no VP/game source archaeology or custom Lua development occurred.
- Compact plot observation omits occupancy/city flags; no separate general promotion-acquirability read was found. Existing immediate mutation guards covered both in this successful run. No catalog expansion was necessary. A compact two-candidate observation found land before any spawn attempt.
- Dynamic batching removed manual ID copying and model turns between spawn, XP, promotion and inspection, while retaining separate postconditions. Known observations were batched too. No failed gameplay batch, uncertain gameplay write, automatic retry or rollback occurred.

No genuine toolkit defect was established. The integration success criterion was met after startup recovery with one live executor at a time, established recipes and no ad hoc Lua or feature-specific scripts. Tool orchestration needed more coordination than gameplay execution.

Recorded-output checks: `assertions.json` contains nine passing assertions over batch completion, references, promotion acquisition, resource accounting, unit lineage, original-warrior state, unchanged turn and bounded log checks. All evidence JSON files parse successfully. These are checks of the recorded real runtime observations, not mocked gameplay tests.

## Limits and smallest next action

Friendship offers/renewals, acknowledgements and leader-root closure are **not runtime-tested by this run**. Stale/negative resource guards, failed-reference/partial-batch recovery, sea spawns, other promotions/resources, AI/autoplay and downstream yields/history were outside scope. No DLL compilation or new gameplay tests were performed. The original run left catalog statuses unchanged; evidence finalization subsequently updated only the supported classifications below.

Retain the complete exec_command result and poll its returned session ID for long relay commands. At the next naturally occurring diplomatic interruption in an authorized disposable fixture, exercise the existing inspect/decline/closure route. No speculative runner fix or benchmark is needed. At the end of the recorded live run, the disposable game was left open at turn 0 with warrior 1032 promoted and +2 Paper; no restoration was attempted. Finalization did not query the current game.

## Evidence finalization and workflow maintenance

All nine assertions were recomputed from the saved observations and matched `assertions.json`. JSON validity, plan/report/catalog references, the recorded execution order and incremental log ordering were checked. The full-health capture in `attempts.json` was explicitly sanitized to remove the installation path/application developer names, and its repository home path was normalized. No credential/token values were found. Meaningful observations, plans and startup incident evidence were retained; the initial startup's unavailable terminal result was not fabricated.

| Recipe classification change | Supporting operation |
|---|---|
| `scenario.unit.spawn`: NOT_TESTED → RUNTIME_TESTED | One land Warrior spawn; `spawn-promote-inspect.json` step 1 plus `final.json`. |
| `scenario.unit.xp`: existing status retained, additional evidence | Explicit XP100=1000 and ready=true; batch step 2. Earlier evidence remains intact. |
| `scenario.unit.promotion`: NOT_TESTED → RUNTIME_TESTED | Shock I present=true on 1032, batch step 3 and separate step-4 membership read. Removal and other variants remain unexercised. |
| `scenario.unit.inspect` branch `promotions=true`: NOT_TESTED → RUNTIME_TESTED | Nonempty Warrior membership in fixture, batch step 4 and final reads. Default-branch prior evidence retained; empty/bounds variants not certified. |
| `scenario.player.resource.inspect`: NOT_TESTED → RUNTIME_TESTED | Paper 0/0/0 in `fixture.json` and 2/0/2 in the separate adjustment observation. |
| `scenario.player.resource.adjust`: NOT_TESTED → RUNTIME_TESTED | Guarded positive Paper +2 in `paper-adjust.json`, with unchanged used and turn. |

Every new catalog claim records VP 5.4.8, CP/VP/EUI plus Envoy Rework configuration, the exact operation and untested scope. Older build strings remain attached to their earlier evidence; they are not attributed to this session. Dynamic reference propagation is an integration result here, without a fabricated per-recipe status for the Python batch executor. Diplomatic metadata remains NOT_TESTED.

Installed skill changes, outside this Git repository:

- `~/.codex/skills/vp-live-test/SKILL.md`: retain complete execution results, distinguish outer cell IDs from nested persistent terminal sessions, poll until terminal or explicitly unresolved, preserve critical structured outcomes, and inspect/recover without replay when output is unavailable. Small reads do not require separate files.
- `~/.codex/skills/vp-delegated-task/SKILL.md`: retain/poll results and include unresolved command identifiers, last acknowledgement and evidence in handoffs. No orchestrator change was needed.

These installed skills are not independently Git-controlled; they were updated and validated in place, not copied into this repository. `civ5_live.py` and Lua templates were not changed: the evidence identifies an agent execution/handoff failure, not a proven startup-helper defect.

Finalization checks: full unittest suite **142 tests, OK, 19 skipped** because no Lua interpreter is installed; `validate.py`: **STATIC_VALIDATED**, 90 recipes, 77 templates, no problems; Lua 5.1 compilation **NOT_TESTED**, luac5.1 unavailable. Both modified skills passed installed `skill-creator/scripts/quick_validate.py`. JSON/reference checks and `git diff --check` passed. These maintenance checks do not add new runtime coverage.
